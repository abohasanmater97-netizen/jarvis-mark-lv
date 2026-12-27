"""Build the private, laptop-specific JARVIS Deck APK on Windows."""

import argparse
import ipaddress
import os
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "outputs" / "android" / "JarvisDeck.apk"


def server_identity():
    sys.path.insert(0, str(ROOT))
    from dashboard.server import CERTS_DIR, PORT, _local_ip

    address = ipaddress.IPv4Address(_local_ip())
    if not address.is_private or address.is_loopback or address.is_link_local:
        raise RuntimeError("Connect to a private Wi-Fi network before building the deck.")
    origin = f"https://{address}:{PORT}"
    certificate = CERTS_DIR / "jarvis.crt"
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=str(certificate))
    with urllib.request.urlopen(origin + "/login", context=context, timeout=5) as response:
        if response.status != 200 or b"jarvis_device_token" not in response.read():
            raise RuntimeError("Start the JARVIS phone dashboard on this PC first.")
    return origin, certificate


def run(*args, cwd=None, env=None):
    subprocess.run(args, cwd=cwd, env=env, check=True)


def signing_identity(jdk):
    import win32crypt

    folder = Path(os.environ["LOCALAPPDATA"]) / "JARVIS" / "deck-signing"
    folder.mkdir(parents=True, exist_ok=True)
    key = folder / "deck.p12"
    secret = folder / "password.dpapi"
    if key.exists() and not secret.exists():
        raise RuntimeError("Restore the signing password backup for this key.")
    if not secret.exists():
        data = win32crypt.CryptProtectData(
            secrets.token_urlsafe(32).encode(), "JARVIS Deck", None, None, None, 0
        )
        with secret.open("xb") as handle:
            handle.write(data)
    env = os.environ.copy()
    env["DECK_SIGNING_PASS"] = win32crypt.CryptUnprotectData(secret.read_bytes(), None, None, None, 0)[
        1
    ].decode()
    if not key.exists():
        run(
            jdk / "keytool.exe",
            "-genkeypair",
            "-storetype",
            "PKCS12",
            "-keystore",
            key,
            "-alias",
            "deck",
            "-keyalg",
            "RSA",
            "-keysize",
            "3072",
            "-validity",
            "10000",
            "-storepass:env",
            "DECK_SIGNING_PASS",
            "-dname",
            "CN=JARVIS Deck Local",
            env=env,
        )
    return key, env


def build(jdk, tools, platform):
    origin, certificate = server_identity()
    java = jdk / "java.exe"
    aapt = tools / "aapt2.exe"
    signer = tools / "lib" / "apksigner.jar"
    with tempfile.TemporaryDirectory(prefix="jarvis-deck-") as folder:
        work = Path(folder)
        res = work / "res"
        shutil.copytree(HERE / "res", res)
        (res / "raw").mkdir()
        shutil.copyfile(certificate, res / "raw" / "deck_server.crt")
        (res / "values" / "endpoint.xml").write_text(
            f'<resources><string name="deck_origin" translatable="false">{origin}</string></resources>',
            encoding="utf-8",
        )
        classes, generated, dex = (work / name for name in ("classes", "generated", "dex"))
        for path in (classes, generated, dex):
            path.mkdir()
        unsigned = work / "unsigned.apk"
        aligned = work / "aligned.apk"
        signed = work / "signed.apk"
        jar = work / "classes.jar"
        resources = work / "res.zip"
        run(aapt, "compile", "--dir", res, "-o", resources)
        run(
            aapt,
            "link",
            "-I",
            platform,
            "--manifest",
            HERE / "AndroidManifest.xml",
            "--java",
            generated,
            "-o",
            unsigned,
            resources,
        )
        run(
            jdk / "javac.exe",
            "--release",
            "8",
            "-encoding",
            "UTF-8",
            "-classpath",
            platform,
            "-d",
            classes,
            HERE / "DeckActivity.java",
            *generated.rglob("*.java"),
        )
        run(jdk / "jar.exe", "cf", jar, "-C", classes, ".")
        run(
            java,
            "-cp",
            tools / "lib" / "d8.jar",
            "com.android.tools.r8.D8",
            "--release",
            "--min-api",
            "24",
            "--lib",
            platform,
            "--output",
            dex,
            jar,
        )
        run(tools / "aapt.exe", "add", unsigned, "classes.dex", cwd=dex)
        run(tools / "zipalign.exe", "-f", "4", unsigned, aligned)
        key, env = signing_identity(jdk)
        run(
            java,
            "-jar",
            signer,
            "sign",
            "--ks",
            key,
            "--ks-key-alias",
            "deck",
            "--ks-pass",
            "env:DECK_SIGNING_PASS",
            "--out",
            signed,
            aligned,
            env=env,
        )
        run(java, "-jar", signer, "verify", "--verbose", signed)
        run(tools / "zipalign.exe", "-c", "4", signed)
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(signed, OUTPUT)
        print("Verified", OUTPUT.name, OUTPUT.stat().st_size, "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jdk", type=Path, required=True, help="JDK 17 home")
    parser.add_argument("--tools", type=Path, required=True, help="Android SDK build-tools/35.0.0 directory")
    parser.add_argument("--platform", type=Path, required=True, help="Android SDK platform android.jar")
    args = parser.parse_args()
    build(args.jdk / "bin", args.tools, args.platform)
