"""Local MQTT outputs. Only owner-defined names and payloads can reach the broker."""

import ipaddress
import os
import threading

from core import confirm


def command(settings, target, mode):
    devices = settings.get("outputs", {})
    if not isinstance(devices, dict) or not devices:
        return "No MQTT outputs are configured."
    if mode == "list":
        return "MQTT outputs · " + ", ".join(sorted(devices))
    if mode not in {"on", "off"} or target not in devices:
        return "Choose a configured MQTT output by its exact name and say on or off."
    cfg = devices[target]
    topic = cfg.get("topic", "")
    value = cfg.get(mode)
    if (
        not topic
        or topic.startswith("$")
        or any(c in topic for c in "+#\0")
        or not isinstance(value, str)
        or not 0 < len(value) <= 128
    ):
        raise ValueError("Invalid MQTT output configuration.")
    addr = ipaddress.ip_address(settings.get("host", "127.0.0.1"))
    if not addr.is_private or addr.is_multicast or addr.is_unspecified:
        raise ValueError("Use a loopback or private network broker address.")
    port = int(settings.get("port", 1883 if addr.is_loopback else 8883))
    if not 1 <= port <= 65535:
        raise ValueError("Invalid MQTT port.")
    tls = not addr.is_loopback or settings.get("tls", False)
    return confirm.request(
        "mqtt",
        f"Turn {target} {mode}?",
        f"Send one MQTT command to {addr}.",
        lambda: publish(str(addr), port, tls, topic, value),
    )


def publish(host, port, tls, topic, value):
    from paho.mqtt import client as mqtt

    ready = threading.Event()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, reconnect_on_failure=False)
    client.connect_timeout = 3
    if tls:
        client.tls_set()
    if user := os.environ.get("JARVIS_MQTT_USER"):
        client.username_pw_set(user, os.environ.get("JARVIS_MQTT_PASSWORD"))

    def connected(client, userdata, flags, reason_code, properties):
        ready.set()

    client.on_connect = connected
    try:
        client.connect(host, port, keepalive=15)
        client.loop_start()
        if not ready.wait(4) or not client.is_connected():
            return "Broker unavailable. Nothing was sent."
        receipt = client.publish(topic, payload=value, qos=1, retain=False)
        receipt.wait_for_publish(timeout=4)
        if receipt.is_published():
            return "Broker acknowledged the command. Physical state is unverified."
        return "Delivery is uncertain. Check the device before retrying."
    except (OSError, RuntimeError, ValueError):
        return "MQTT failed. Check the broker and device before retrying."
    finally:
        client.disconnect()
        client.loop_stop()
