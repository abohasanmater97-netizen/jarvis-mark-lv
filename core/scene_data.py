"""Validation, stable IDs, and revisions for structured 3D diagrams."""
from __future__ import annotations

import math
import re
import threading
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from core.reference_models import ASSETS

if TYPE_CHECKING:
    from numpy import ndarray

SHAPES = ("sphere", "ellipsoid", "capsule", "cone", "torus", "wedge", "box", "board", "chip", "cylinder", "connector", "area",
          "heat-spreader", "substrate", "die", "contact-array", "bracket", "fan", "heatsink", "header", "passive-bank")
PRESETS = ("pcb", "esp32", "framework-card", "hardware", "cpu", "gpu", "motherboard", "ram", "ssd",
           "system", "floor-plan", "solar-system", "atom", "pyramid", "human-hand")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,39}")
HEX = re.compile(r"#[0-9a-fA-F]{6}")


@dataclass(frozen=True)
class Part:
    id: str
    label: str
    x: float = 0
    y: float = 0
    z: float = 0
    shape: str = "box"
    width: float = 0.5
    depth: float = 0.5
    height: float = 0.4
    color: str = "#59abb5"
    detail: str = ""
    layer: float = 0
    reference: str = ""
    asset: str = ""
    rx: float = 0
    ry: float = 0
    rz: float = 0

    @property
    def position(self):
        return self.x, self.y, self.z


@dataclass(frozen=True)
class Link:
    id: str
    start: str
    end: str
    label: str = ""
    style: str = "line"
    waypoints: tuple[tuple[float, float, float], ...] = ()


@dataclass(frozen=True, eq=False)
class Surface:
    vertices: ndarray
    triangles: ndarray
    normals: ndarray
    colors: ndarray
    gloss: float = 0.0


@dataclass(frozen=True)
class Scene:
    title: str
    description: str
    parts: tuple[Part, ...]
    links: tuple[Link, ...] = ()
    guides: tuple[tuple[tuple[float, float, float], ...], ...] = ()
    revision: int = 0
    separated: float = 0
    stages: bool = False
    mesh: tuple[str, tuple] | None = None
    meshes: tuple[tuple[str, tuple], ...] = ()
    view: tuple[float, float] | None = None
    surfaces: tuple[tuple[str, Surface], ...] = ()


def _ring(radius, tilt=0.0):
    return tuple(
        (radius * math.cos(angle), radius * math.sin(angle) * math.cos(tilt),
         radius * math.sin(angle) * math.sin(tilt))
        for angle in (math.tau * step / 90 for step in range(91))
    )


def _pcb():
    parts = (
        Part("board", "Printed circuit board", shape="board", width=5.4, depth=3.4, height=0.15,
             color="#237058", detail="The board mechanically supports the parts. Conductive traces on or between its layers connect their pins."),
        Part("mcu", "Microcontroller", -0.65, 0.12, 0.22, "chip", 0.95, 0.9, 0.27, "#394854",
             "U1 runs the firmware, reads inputs and drives outputs. Its exact connections depend on the selected device."),
        Part("usb", "USB connector", -2.32, 0.30, 0.23, "connector", 0.68, 0.79, 0.28, "#a9bac3",
             "J1 provides a cable connection. A real design must route the required data and power connections according to the connector and controller."),
        Part("regulator", "Voltage regulator", -1.16, -1.02, 0.19, "chip", 0.63, 0.45, 0.21, "#46485f",
             "U2 supplies the stable rail needed by the circuit. Input and output capacitors support regulator stability."),
        Part("capacitor", "Decoupling capacitor", -0.31, -0.92, 0.14, "box", 0.20, 0.33, 0.12, "#dcb580",
             "C1 supplies nearby switching current and helps limit voltage noise at a device's power pins."),
        Part("led", "Status LED", 1.45, 1.08, 0.20, "cylinder", 0.29, 0.29, 0.25, "#f6a746",
             "D1 shows an output state. A suitable series resistor limits current in a real circuit."),
        Part("header", "I/O header", 2.05, -0.34, 0.29, "connector", 0.5, 1.55, 0.42, "#977bc1",
             "J2 exposes power, ground and selected signals. Use the schematic to confirm a particular pinout."),
    )
    links = tuple(Link(ident, start, end, label, "trace") for ident, start, end, label in (
        ("input-power", "usb", "regulator", "Input power"),
        ("usb-data", "usb", "mcu", "USB data path"),
        ("power", "regulator", "capacitor", "Regulated rail"),
        ("rail", "capacitor", "mcu", "Logic supply"),
        ("status", "mcu", "led", "Status output"),
        ("io", "mcu", "header", "External signals"),
    ))
    return Scene("Circuit board", "Illustrative layout. The traces show signal paths and omit production routing and pin assignments.", parts, links)


def _hardware():
    parts = (
        Part("case", "Chassis tray", shape="board", width=5.5, depth=3.7, color="#415b6d",
             detail="The chassis mounts and protects the hardware while allowing cooling airflow."),
        Part("motherboard", "Motherboard", -0.42, 0.35, 0.28, "board", 3.7, 2.55, 0.12, "#2f795f",
             "The main board connects processor, memory, storage and expansion."),
        Part("cpu", "CPU and cooler", -0.85, 0.65, 0.72, "cylinder", 1.09, 1.09, 0.75, "#abbdcd",
             "The processor executes instructions. The cooler moves heat into the system airflow."),
        Part("ram", "Memory modules", 0.18, 0.75, 0.62, "box", 0.62, 1.4, 0.53, "#77bb9c",
             "RAM holds the active working set and loses that state when power is removed."),
        Part("gpu", "Graphics card", -0.55, -0.58, 0.65, "box", 2.5, 0.48, 0.61, "#7564a5",
             "The expansion card handles graphics and other highly parallel workloads."),
        Part("storage", "Solid-state drive", 1.7, 0.67, 0.53, "box", 0.7, 1.22, 0.23, "#c4b176",
             "The SSD keeps files and applications when power is off."),
        Part("power", "Power supply", 1.55, -1.02, 0.58, "box", 1.42, 0.98, 0.68, "#6e85a1",
             "The power supply converts mains electricity into the DC outputs used inside the PC."),
    )
    return Scene("PC hardware layout", "Representative placement. Exact positions and connector types vary by case and motherboard.", parts)


def _esp32():
    parts = (
        Part("board", "DevKitC V4 board", shape="board", width=2.48, depth=5.12,
             height=0.14, color="#24565f", detail="Representative geometry with component labels cross-referenced to the Espressif schematic."),
        Part("module", "ESP-WROOM-32 module", 0, 1.05, 0.22, "heat-spreader", 1.58, 1.66, 0.24, "#98aeb2",
             "The soldered module contains the ESP32, flash and RF circuitry.", reference="ESP-WROOM-32",
             asset="kicad-esp32-wroom"),
        Part("antenna", "PCB antenna area", 0, 2.07, 0.13, "substrate", 1.53, 0.40, 0.10, "#2e6c61",
             "The antenna occupies the edge of the module."),
        Part("bridge", "CP2102N USB-to-UART", 0.10, -1.55, 0.16, "chip", 0.46, 0.44, 0.15, "#566174",
             "Converts USB data to the serial connection used for development and firmware loading.", reference="CP2102N",
             asset="kicad-qfn-28"),
        Part("usb", "J1 · Micro-USB", 0, -2.23, 0.20, "connector", 0.72, 0.66, 0.30, "#a2b8c6",
             "Connects the board to a USB host and provides USB power.", reference="USB_CON", asset="kicad-usb-micro"),
        Part("regulator", "U2 · AMS1117-3.3", -0.46, -0.64, 0.21, "chip", 0.46, 0.56, 0.27, "#343d50",
             "Supplies the module's 3.3 V rail.", reference="AMS1117-3.3"),
        Part("left", "J2 · I/O header", -1.03, 0, 0.24, "header", 0.25, 4.18, 0.36, "#273944",
             "One bank of developer-accessible module pins.", reference="J2"),
        Part("right", "J3 · I/O header", 1.03, 0, 0.24, "header", 0.25, 4.18, 0.36, "#273944",
             "The other bank of developer-accessible module pins.", reference="J3"),
        Part("boot", "BOOT switch", 0.71, -2.04, 0.19, "box", 0.32, 0.36, 0.22, "#91a4af",
             "Holds the boot pin low during reset to enter the firmware download mode.", reference="SW2"),
        Part("reset", "EN / Reset switch", -0.71, -2.04, 0.19, "box", 0.32, 0.36, 0.22, "#91a4af",
             "Resets the module through its enable input.", reference="SW1"),
    )
    links = tuple(Link(identity, a, b, title, "trace") for identity, a, b, title in (
        ("usb-pair", "usb", "bridge", "USB data"), ("uart", "bridge", "module", "UART"),
        ("board-power", "usb", "regulator", "USB power"), ("vdd", "regulator", "module", "3.3 V"),
        ("io-left", "module", "left", "GPIO"), ("io-right", "module", "right", "GPIO"),
    ))
    return Scene("ESP32-DevKitC V4", "Illustrative board layout with KiCad component CAD. Open the Espressif schematic to locate selected labels.", parts, links)


def _framework_card():
    part = Part("enclosure", "Threaded-insert enclosure", shape="box", width=4.6875, depth=5, height=1.0625,
                detail="Framework's printable expansion-card enclosure. The CAD includes the connector opening and threaded-insert mounting points.",
                asset="framework-expansion-card")
    return Scene("Framework expansion card", "Manufacturer CAD published by Framework Computer under CC BY 4.0.",
                 (part,))


def _gpu():
    parts = (
        Part("pcb", "Graphics card PCB", shape="board", width=5.85, depth=2.85, height=0.16, color="#26565b",
             detail="Carries the GPU, video memory and power-conversion components.", layer=-0.72),
        Part("gpu", "Graphics processor", -0.48, 0.05, 0.18, "die", 1.22, 1.19, 0.2, "#6a9ec3",
             "Executes rendering and data-parallel computing workloads."),
        *(Part(f"vram-{i+1}", f"GDDR package {i+1}", x, y, 0.13, "chip", 0.48, 0.31, 0.12, "#613b65",
               "High-bandwidth graphics memory buffers resources and frame data.")
          for i, (x, y) in enumerate(((-1.38,-0.70),(-1.38,0.74),(-0.47,-0.9),(-0.47,0.94),(0.48,-0.67),(0.47,0.68)))),
        Part("power", "Voltage regulator bank", -2.22, 0, 0.19, "substrate", 0.71, 2.12, 0.27, "#5d6658",
             "Power stages and inductors supply the low-voltage rails consumed by the GPU and memory."),
        Part("pci", "PCIe edge connector", 0.73, -1.44, 0.01, "contact-array", 2.2, 0.27, 0.09, "#bd9e58",
             "Connects to the motherboard PCIe slot.", -0.72),
        Part("sink", "Fin stack and heat pipes", 0.04, 0, 0.5, "heatsink", 5.45, 2.5, 0.37, "#7a909d",
             "A cold plate and heat pipes move heat to large fins.", 0.88),
        *(Part(f"fan-{i+1}", f"Axial fan {i+1}", x, 0, 0.9, "fan", 1.53, 1.53, 0.27, "#4f778d",
               "Draws air through the fins.", 1.78) for i, x in enumerate((-1.74, 0, 1.74))),
    )
    links = tuple(Link(f"memory-{i}", "gpu", f"vram-{i}", "Memory bus", "trace") for i in range(1, 7))
    return Scene("Graphics card · exploded view", "Representative triple-fan card with graphics processor, VRAM, power stages and cooler.",
                 parts, links, separated=0.90)


def _motherboard():
    return Scene("Desktop motherboard · ATX layout", "Representative ATX layout. Open the CPU socket, DIMMs, GPU slot or M.2 slot for a closer look.", (
        Part("board", "ATX multilayer board", shape="board", width=5.9, depth=4.9, height=0.15, color="#285a50"),
        Part("cpu", "LGA CPU socket", -0.66, 0.78, 0.21, "contact-array", 1.32, 1.32, 0.26, "#ae8b51", "The processor seats here."),
        Part("vrm", "VRM heatsink", -1.74, 1.16, 0.31, "heatsink", 0.53, 1.82, 0.52, "#94a6b4", "Cools the CPU power-delivery stages."),
        Part("io", "Rear I/O", -2.53, 1.32, 0.32, "connector", 0.61, 1.5, 0.55, "#7497ae", "External USB, audio, network and display connectors."),
        *(Part(f"dimm-{i+1}", f"DIMM slot {i+1}", 0.39 + i * 0.23, 0.93, 0.19, "connector", 0.15, 2.13, 0.24,
               "#8c72a5", "Connects a memory module to a channel of the CPU memory controller.") for i in range(4)),
        Part("gpu", "PCIe x16 slot", -0.43, -1.05, 0.19, "connector", 2.66, 0.20, 0.27, "#66a5aa", "Full-length expansion slot commonly used by the graphics card."),
        Part("storage", "M.2 socket", 0.28, -0.41, 0.17, "connector", 1.68, 0.21, 0.17, "#b5a268", "Connects a compatible M.2 SSD."),
        Part("chipset", "Chipset heatsink", 1.8, -1.16, 0.26, "heatsink", 1.25, 1.04, 0.37, "#778c9c", "Covers the platform chipset and supplies additional peripheral connectivity."),
    ), (Link("cpu-gpu", "cpu", "gpu", "PCIe lanes", "trace"),
        Link("cpu-ram", "cpu", "dimm-1", "Memory channel", "trace"),
        Link("cpu-nvme", "cpu", "storage", "Storage link", "trace")))


def _module(storage):
    title = "M.2 NVMe SSD · component layout" if storage else "DDR memory · module layout"
    parts = [Part("board", "Module PCB", shape="board", width=5.24, depth=1.63, height=0.15, color="#235e54")]
    if storage:
        parts.extend((Part("controller", "NVMe controller", -1.52, 0.0, 0.18, "die", 0.82, 0.81, 0.23,
                           "#7aa7c5", "Schedules flash operations and talks to the host over PCIe."),
                      Part("connector", "M-key connector", -2.41, 0.0, 0.01, "contact-array", 0.28, 1.49, 0.1,
                           "#c5a250", "The keyed edge mates with the M.2 socket.")))
        items, color = (("NAND flash 1", -0.31), ("NAND flash 2", 0.88), ("NAND flash 3", 1.97)), "#676694"
    else:
        parts.append(Part("connector", "DIMM edge contacts", 0, -0.75, 0.02, "contact-array", 4.96, 0.22,
                          0.10, "#c5a250", "The gold contacts mate with the socket and carry the memory bus."))
        items, color = tuple((f"DRAM package {i+1}", (i - 3.5) * 0.61) for i in range(8)), "#736795"
    for i, (label, x) in enumerate(items):
        parts.append(Part(f"chip-{i+1}", label, x, 0.09, 0.17, "chip", 0.84 if storage else 0.46, 0.74, 0.18,
                          color, "Stores data in NAND flash." if storage else "Stores a portion of the module's volatile working memory."))
    return Scene(title, "Representative component placement and package geometry.", tuple(parts))


def _cpu():
    return Scene(
        "Desktop CPU · package cutaway",
        "Representative desktop LGA processor. Slide Explode to see how the heat spreader, silicon, substrate and socket contacts fit together.",
        (
            Part("socket", "LGA socket", 0, 0, -0.56, "substrate", 4.7, 4.18, 0.32, "#394656",
                 "The motherboard socket aligns the package and holds it against spring contacts.", -1.55),
            Part("contacts", "Gold lands", 0, 0, -0.29, "contact-array", 3.98, 3.55, 0.10, "#d9ab55",
                 "Flat lands on the underside carry power, ground and signals. The visible grid is illustrative.", -0.8),
            Part("substrate", "Package substrate", 0, 0, -0.11, "substrate", 4.35, 3.88, 0.23, "#1e715d",
                 "This multilayer board fans fine-pitch die connections out to the much larger socket array."),
            Part("compute", "Compute die", -0.81, 0.06, 0.14, "die", 1.60, 2.18, 0.20, "#558ab9",
                 "The compute die contains execution cores and nearby cache. Open it to inspect an example core layout.", 0.72),
            Part("io", "I/O die", 0.94, 0.04, 0.13, "die", 1.34, 1.85, 0.18, "#997bb0",
                 "The I/O die can connect cores to memory and PCIe devices. Layout and integration depend on the actual CPU.", 0.72),
            Part("passives", "Decoupling capacitors", 0, -1.47, 0.075, "passive-bank", 2.78, 0.27, 0.10, "#b9a69b",
                 "Small capacitors near the silicon help steady supply rails as the workload changes."),
            Part("interface", "Thermal interface", 0, 0, 0.35, "heat-spreader", 3.37, 2.46, 0.08, "#807d99",
                 "A thin thermal interface fills microscopic gaps and conducts heat into the spreader.", 1.56),
            Part("lid", "Integrated heat spreader", 0, 0, 0.57, "heat-spreader", 3.8, 3.40, 0.34, "#8e9fac",
                 "The nickel-coloured lid spreads heat from the silicon over the cooler's contact surface.", 2.35),
        ),
        (Link("fabric", "compute", "io", "On-package interconnect"),),
        separated=0.90,
    )


def detail_scene(scene, ident):
    part = next((part for part in scene.parts if part.id == ident), None)
    if part is None:
        raise ValueError("Select a part to open its details.")
    if scene.title.startswith(("PC hardware", "Desktop motherboard")):
        nested = {"cpu": "cpu", "gpu": "gpu", "motherboard": "motherboard", "ram": "ram", "storage": "ssd"}
        target = "ram" if ident.startswith("dimm-") else nested.get(ident)
        if target:
            return preset(target)
    if ident == "compute" and scene.title.startswith("Desktop CPU"):
        blocks = (
            Part("silicon", "Silicon die", 0, 0, -0.14, "substrate", 4.8, 3.4, 0.15, "#244357"),
            *(Part(f"core-{index + 1}", f"Core {index + 1}", x, y, 0.08, "die", 1.25, 0.87, 0.22,
                   "#4b9bc7", "Executes instructions and has private caches in this example.")
              for index, (x, y) in enumerate(((-1.28, 0.94), (-1.28, -0.94), (1.28, 0.94), (1.28, -0.94)))),
            Part("shared-cache", "Shared cache", 0, 0, 0.13, "die", 0.73, 2.45, 0.36, "#d59a5a",
                 "Stores frequently reused data close to the cores."),
        )
        return Scene("Compute die · functional blocks", "Illustrative floor plan with four example cores and a shared cache.",
                     blocks, tuple(Link(f"bus-{index}", f"core-{index}", "shared-cache", "Cache access")
                                   for index in range(1, 5)), stages=True)
    neighbours = [link.end if link.start == ident else link.start for link in scene.links
                  if ident in (link.start, link.end)]
    included = {ident, *neighbours}
    parts = tuple(replace(item, layer=0) for item in scene.parts if item.id in included)
    links = tuple(link for link in scene.links if link.start in included and link.end in included)
    return Scene(part.label, part.detail or f"Isolated from {scene.title}.", parts, links)


def _system():
    parts = (
        Part("client", "Client", -2.25, 0.10, 0, "connector", 0.8, 0.72, 0.44, "#65b8e4",
             "Sends a request and renders the response."),
        Part("gateway", "Gateway", -0.85, 0.10, 0.18, "box", 0.85, 0.79, 0.62, "#61bbaa",
             "Routes requests to a service. Its responsibilities can include authentication or rate limiting."),
        Part("service", "Application service", 0.64, 0.38, 0.46, "box", 0.96, 0.89, 0.87, "#8e80cb",
             "Runs the business logic and reads from or writes to storage."),
        Part("database", "Database", 2.17, 0.90, 0.45, "cylinder", 0.69, 0.69, 0.9, "#daaf70",
             "Stores persistent records and serves queries."),
        Part("worker", "Background worker", 1.65, -0.98, 0.12, "chip", 0.82, 0.84, 0.42, "#72b9a8",
             "Runs slow or scheduled work independently of the immediate request."),
    )
    links = (
        Link("request", "client", "gateway", "Request"),
        Link("routing", "gateway", "service", "Route"),
        Link("query", "service", "database", "Query"),
        Link("job", "service", "worker", "Queue work"),
    )
    return Scene("Connected system", "Follow the paths from the client to request handling, storage, and background work.", parts, links)


def _floor():
    parts = (
        Part("work", "Work area", -1.18, 0.45, 0, "area", 2.2, 2.18, 0.16, "#306a7d",
             "The work area has open access to the hall."),
        Part("storage", "Storage", 1.17, 0.88, 0, "area", 2.15, 1.33, 0.16, "#63689b",
             "Shelves and equipment can be staged here."),
        Part("meeting", "Meeting space", 1.17, -0.80, 0, "area", 2.15, 1.82, 0.16, "#347b71",
             "This space opens onto the circulation route."),
        Part("hall", "Hall", -1.18, -1.17, 0, "area", 2.2, 0.94, 0.14, "#536779",
             "The hall connects the entrance, work area, and meeting space."),
        Part("desk", "Desk", -1.72, 0.65, 0.33, "box", 0.8, 0.58, 0.51, "#d3a66a",
             "An example fixture inside the work area."),
        Part("shelves", "Shelves", 1.27, 1.21, 0.44, "box", 1.21, 0.34, 0.73, "#ae9fce",
             "An example storage fixture."),
        Part("table", "Meeting table", 1.30, -0.82, 0.38, "box", 1.03, 0.63, 0.59, "#84c6a0",
             "A freestanding fixture in the meeting space."),
    )
    return Scene("Floor plan", "Example room layout. Coordinates are relative diagram units.", parts)


def _teaching(name):
    if name == "solar-system":
        parts = [Part("sun", "Sun", shape="sphere", width=0.65, color="#ffc75b",
                      detail="The Sun contains most of the mass in the solar system.")]
        rings = []
        planets = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
        colors = ("#bfab8e", "#e8bf81", "#65b9ee", "#d67957", "#dcab75", "#e6cf9e", "#8dd7d7", "#8c9dea")
        for index, (label, color) in enumerate(zip(planets, colors), start=1):
            orbit = 0.36 + index * 0.29
            angle = index * 1.85
            diameter = (0.14, 0.16, 0.19, 0.15, 0.37, 0.32, 0.23, 0.23)[index - 1]
            parts.append(Part(label.lower(), label, orbit * math.cos(angle), orbit * math.sin(angle),
                              shape="sphere", width=diameter, color=color, detail=f"Planet {index} from the Sun."))
            rings.append(_ring(orbit))
        return Scene("Solar system", "Planet size and orbit spacing are schematic.", tuple(parts), guides=tuple(rings))
    if name == "atom":
        rings = tuple(_ring(1.55, angle) for angle in (0, 1.05, 2.1))
        parts = [Part("nucleus", "Nucleus", shape="sphere", width=0.65, color="#e3b67c")]
        for index, path in enumerate(rings):
            parts.append(Part(f"electron-{index + 1}", f"Electron {index + 1}", *path[12 + index * 19],
                              shape="sphere", width=0.19, color="#83bee7"))
        return Scene("Atom", "The paths illustrate a historical model. Real electrons occupy orbitals.", tuple(parts), guides=rings)
    base = ((-1.2, -1.2, -1), (1.2, -1.2, -1), (1.2, 1.2, -1), (-1.2, 1.2, -1))
    apex = (0, 0, 1.45)
    return Scene("Square pyramid", "Rotate to compare the square base and the four triangular faces.",
                 (Part("apex", "Apex", *apex, shape="sphere", width=0.22),
                  Part("base", "Base corner", *base[1], shape="sphere", width=0.18)),
                 guides=(base + (base[0],), *((point, apex) for point in base)))


def _human_hand():
    def segment(ident, label, a, b, width, color, detail):
        dx, dy, dz = (end - start for start, end in zip(a, b))
        center = tuple((start + end) / 2 for start, end in zip(a, b))
        tilt = -math.degrees(math.atan2(math.hypot(dx, dy), dz))
        turn = math.degrees(math.atan2(dy, dx)) - 90
        return Part(ident, label, *center, "capsule", width, width * .84,
                    math.dist(a, b) + width * .55, color, detail, rx=tilt, rz=(turn + 180) % 360 - 180)

    parts = [
        Part("wrist", "Wrist", 0, -1.95, -.07, "capsule", 1.69, .65, 1.55, "#ba805f",
             "The wrist connects the hand to the forearm.", rx=-90),
        Part("palm", "Palm", 0, -.42, -.03, "ellipsoid", 2.82, 3.16, .86, "#cd9573",
             "The metacarpal bones form the main structure of the palm."),
        Part("thumb-base", "Thumb base", -.87, -.62, .015, "ellipsoid", 1.18, 1.96, .83, "#ca9270",
             "The thumb's metacarpal joins the wrist at a joint that helps the thumb oppose the fingers.", rz=32),
    ]
    fingers = (
        ("index", ((-.91, .60, .04), (-1.10, 1.73, .10), (-1.19, 2.55, .12), (-1.23, 3.16, .08)), .62),
        ("middle", ((-.23, .80, .04), (-.29, 2.05, .11), (-.31, 2.96, .13), (-.31, 3.63, .09)), .65),
        ("ring", ((.44, .72, .03), (.52, 1.88, .08), (.63, 2.70, .12), (.70, 3.27, .08)), .61),
        ("little", ((1.03, .41, .01), (1.23, 1.35, .05), (1.38, 2.02, .08), (1.47, 2.48, .04)), .49),
        ("thumb", ((-1.14, -.58, .02), (-1.85, .05, .08), (-2.34, .75, .09)), .72),
    )
    for name, joints, width in fingers:
        labels = ("proximal", "distal") if name == "thumb" else ("proximal", "middle", "distal")
        for index, (label, a, b) in enumerate(zip(labels, joints, joints[1:])):
            parts.append(segment(f"{name}-{label}", f"{name.title()} · {label} phalanx",
                                 a, b, width * (1 - .11 * index), ("#ce9473", "#dba682", "#e5b18e")[index],
                                 f"The {label} phalanx is a bone in the {name} digit. This model marks its position on the outer hand."))
    return Scene("Human hand · anatomy overview",
                 "Illustrative hand with five digits. Select the palm, wrist or a finger segment to inspect it.",
                 tuple(parts), view=(-90, 73))


def preset(name):
    factory = {"pcb": _pcb, "esp32": _esp32, "framework-card": _framework_card, "hardware": _hardware, "cpu": _cpu, "gpu": _gpu,
               "motherboard": _motherboard, "ram": lambda: _module(False), "ssd": lambda: _module(True),
               "system": _system, "floor-plan": _floor, "human-hand": _human_hand}.get(name)
    return factory() if factory else _teaching(name)


def _id(value, description):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError(f"{description} must be a short ID, for example 'main-board'.")
    return value


def _text(data, key, default, maximum):
    value = data.get(key, default)
    return str(value if value is not None else default).strip()[:maximum]


def _number(raw, minimum, maximum, name):
    if isinstance(raw, bool):
        raise ValueError(f"{name} must be a number.")
    value = float(raw)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return value


def _items(data, key, maximum):
    items = data.get(key, [])
    if not isinstance(items, list) or len(items) > maximum:
        raise ValueError(f"{key} must be a list with at most {maximum} entries.")
    return items


def _part(item, previous):
    ident = _id(item.get("id"), "Part ID")
    old = previous or Part(ident, ident)
    raw_shape = _text(item, "shape", old.shape, 16)
    if raw_shape not in SHAPES:
        raise ValueError(f"Unknown shape: {raw_shape}.")
    color = _text(item, "color", old.color, 20)
    if not HEX.fullmatch(color):
        raise ValueError("Use a six-digit hex color such as #65b8e4.")
    coords = [_number(item.get(axis, getattr(old, axis)), -20, 20, axis) for axis in ("x", "y", "z")]
    dimensions = [_number(item.get(axis, getattr(old, axis)), 0.04, 12, axis)
                  for axis in ("width", "depth", "height")]
    asset = _text(item, "asset", old.asset, 40)
    if asset and asset not in ASSETS:
        raise ValueError("Choose a known engineering reference asset.")
    rotation = [_number(item.get(axis, getattr(old, axis)), -360, 360, axis)
                for axis in ("rx", "ry", "rz")]
    return Part(ident, _text(item, "label", old.label, 64) or ident, *coords, raw_shape,
                *dimensions, color, _text(item, "detail", old.detail, 600),
                _number(item.get("layer", old.layer), -10, 10, "Exploded offset"),
                _text(item, "reference", old.reference, 40), asset, *rotation)


def _link(item, previous):
    ident = _id(item.get("id"), "Connection ID")
    old = previous or Link(ident, "", "")
    style = _text(item, "style", old.style, 12)
    if style not in {"line", "trace"}:
        raise ValueError("Connection style must be line or trace.")
    points = old.waypoints
    if "waypoints" in item:
        points = tuple(tuple(_number(point.get(axis), -20, 20, axis) for axis in ("x", "y", "z"))
                       for point in _items(item, "waypoints", 16))
    return Link(ident, _id(item.get("start", old.start), "Connection start ID"),
                _id(item.get("end", old.end), "Connection end ID"),
                _text(item, "label", old.label, 72), style, points)


class SceneState:
    """Validate and commit an entire update before its Qt view is notified."""
    def __init__(self):
        self._lock = threading.Lock()
        self._scene = None
        self._undo = []
        self._redo = []
        self._revision = 0

    def current(self):
        with self._lock:
            return self._scene

    @property
    def revision(self):
        with self._lock:
            return self._revision

    def _commit(self, scene):
        self._revision += 1
        self._scene = replace(scene, revision=self._revision)
        return self._scene

    def _remember(self):
        if self._scene is not None:
            self._undo.append(self._scene)
            del self._undo[:-32]
        self._redo.clear()

    def navigate(self, action, *, ident=None, expected=None, scene=None, expected_revision=None):
        with self._lock:
            if expected_revision is not None and expected_revision != self._revision:
                raise ValueError("The workspace changed while I built the model. Try the request again.")
            if expected is not None and (self._scene is None or self._scene.revision != expected):
                raise ValueError("The scene changed. Try the action again.")
            if action in {"undo", "redo"}:
                source, target = (self._undo, self._redo) if action == "undo" else (self._redo, self._undo)
                if not source:
                    raise ValueError(f"There is no scene change to {action}.")
                target.append(self._scene)
                return self._commit(source.pop())
            if action == "drill":
                scene = detail_scene(self._scene, ident) if self._scene else None
            if scene is None:
                raise ValueError("Open a scene first.")
            self._remember()
            return self._commit(scene)

    def apply(self, data, *, expected_revision=None):
        with self._lock:
            if expected_revision is not None and expected_revision != self._revision:
                raise ValueError("The workspace changed while I built the model. Try the request again.")
            operation = data.get("operation", "replace")
            if operation not in {"replace", "update"}:
                raise ValueError("Choose replace, update, or inspect.")
            old = self._scene
            expected = data.get("base_revision")
            if expected is not None and (old is None or old.revision != expected):
                raise ValueError("The scene has changed. Inspect the current revision and retry.")
            if operation == "update":
                if old is None:
                    raise ValueError("Open a scene before updating it.")
                if data.get("preset"):
                    raise ValueError("Use replace to open a different preset.")
                starting = old
            else:
                name = data.get("preset")
                if name and name not in PRESETS:
                    raise ValueError(f"Unknown preset: {name}.")
                starting = preset(name) if name else Scene("3D diagram", "", ())
            parts = {part.id: part for part in starting.parts}
            links = {link.id: link for link in starting.links}
            for ident in _items(data, "remove_parts", 64):
                ident = _id(ident, "Part ID")
                parts.pop(ident, None)
                links = {key: link for key, link in links.items() if ident not in (link.start, link.end)}
            for ident in _items(data, "remove_links", 120):
                links.pop(_id(ident, "Connection ID"), None)
            for item in _items(data, "parts", 64):
                ident = _id(item.get("id"), "Part ID")
                parts[ident] = _part(item, parts.get(ident))
            for item in _items(data, "links", 120):
                ident = _id(item.get("id"), "Connection ID")
                links[ident] = _link(item, links.get(ident))

            # Older callers described point-and-edge diagrams with numeric indices.
            points = _items(data, "points", 24)
            for index, point in enumerate(points):
                ident = f"point-{index}"
                parts[ident] = _part({**point, "id": ident, "shape": "sphere", "width": 0.32}, None)
            for index, edge in enumerate(_items(data, "edges", 48)):
                a, b = edge["start"], edge["end"]
                if any(type(value) is not int or not 0 <= value < len(points) for value in (a, b)):
                    raise ValueError("Legacy edge endpoints must be indices in points.")
                ident = f"edge-{index}"
                links[ident] = Link(ident, f"point-{a}", f"point-{b}")

            if not 1 <= len(parts) <= 64 or len(links) > 120:
                raise ValueError("A scene needs 1–64 parts and supports up to 120 connections.")
            if any(link.start not in parts or link.end not in parts or link.start == link.end for link in links.values()):
                raise ValueError("Every connection must refer to two different parts in the scene.")
            candidate = replace(
                starting,
                title=_text(data, "title", starting.title, 80) or starting.title,
                description=_text(data, "description", starting.description, 320),
                parts=tuple(parts.values()), links=tuple(links.values()),
                surfaces=tuple((ident, surface) for ident, surface in starting.surfaces if ident in parts),
                stages=bool(data.get("stages", starting.stages)),
                separated=_number(data.get("separated", starting.separated), 0, 1, "Exploded view"),
            )
            self._remember()
            return self._commit(candidate), operation == "replace"
