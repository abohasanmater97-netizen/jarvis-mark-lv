"""Depth-tested, local model rendering through the ModernGL OpenGL backend."""
from __future__ import annotations

import numpy as np
from PyQt6.QtGui import QImage

_VERTEX = """
#version 330
in vec3 point;
in vec3 normal;
in vec3 albedo;
in float metal;
in float gloss;
in float object_index;
uniform mat3 view;
uniform vec3 target;
uniform vec2 zoom;
uniform vec2 shift;
uniform float clip_range;
uniform vec4 placement[65];
out vec3 surface_normal;
out vec3 surface_colour;
out vec3 world_position;
out float metallic;
out float glazed;
out float visible;
void main() {
    vec4 object = placement[int(object_index + 0.5)];
    world_position = point + object.xyz - target;
    vec3 projected = view * world_position;
    gl_Position = vec4(projected.xy * zoom + shift, -projected.z / clip_range, 1);
    surface_normal = normal;
    surface_colour = albedo;
    metallic = metal;
    glazed = gloss;
    visible = object.w;
}
"""

_FRAGMENT = """
#version 330
in vec3 surface_normal;
in vec3 surface_colour;
in vec3 world_position;
in float metallic;
in float glazed;
in float visible;
uniform vec3 camera;
uniform float clip_range;
out vec4 pixel;
void main() {
    if (visible < 0.5) discard;
    if (metallic < 0) {
        pixel = vec4(surface_colour, 1);
        return;
    }
    vec3 n = normalize(surface_normal);
    vec3 eye = normalize(camera);
    vec3 position = world_position / max(0.1, clip_range / 6.0);
    vec3 key = normalize(vec3(-0.86, 0.81, 1.13) - position);
    vec3 fill = normalize(vec3(0.60, -0.47, 0.65));
    vec3 c = pow(surface_colour, vec3(2.2));
    float lit = 0.34 + 0.52 * max(0, dot(n, key)) + 0.23 * max(0, dot(n, fill));
    float sheen = pow(max(0, dot(n, normalize(key + eye))), mix(14.0, 27.0, metallic));
    float rim = pow(1.0 - max(0.0, dot(n, eye)), 3.0);
    vec3 specular = mix(vec3(0.040), vec3(0.19, 0.22, 0.25) + 0.18 * c, metallic);
    float grain = 0.98 + 0.02 * sin(world_position.x * 310.0 + 0.7 * sin(world_position.y * 12.0));
    vec3 studio = c * lit + specular * sheen * mix(1.0, grain, metallic) + vec3(0.018, 0.034, 0.044) * rim;
    float coat = pow(max(0, dot(n, normalize(key + eye))), 48.0);
    float reflected_fill = pow(max(0, dot(n, normalize(fill + eye))), 55.0);
    studio += glazed * (0.23 * coat + 0.11 * reflected_fill) * vec3(1.0, 0.98, 0.94);
    pixel = vec4(pow(clamp(studio, 0.0, 1.0), vec3(1.0 / 2.2)), 1);
}
"""


class ModelStudio:
    def __init__(self):
        import moderngl

        self.gl = moderngl
        self.context = moderngl.create_standalone_context(require=330)
        self.program = self.context.program(vertex_shader=_VERTEX, fragment_shader=_FRAGMENT)
        self.models = None
        self.vertex_buffer = None
        self.draw_target = None
        self.read_target = None
        self.colour = self.depth = self.resolved = None
        self.dimensions = None

    def _release_targets(self):
        if self.read_target is not None and self.read_target is not self.draw_target:
            self.read_target.release()
        for resource in (self.draw_target, self.colour, self.depth, self.resolved):
            if resource is not None:
                resource.release()

    def _framebuffer(self, dimensions):
        if dimensions == self.dimensions:
            return
        self._release_targets()
        context = self.context
        samples = min(4, context.max_samples)
        if samples >= 2:
            self.colour = context.renderbuffer(dimensions, components=4, samples=samples)
            self.depth = context.depth_renderbuffer(dimensions, samples=samples)
            self.draw_target = context.framebuffer([self.colour], self.depth)
            self.resolved = context.texture(dimensions, components=4)
            self.read_target = context.framebuffer([self.resolved])
        else:
            self.colour = context.texture(dimensions, components=4)
            self.depth = context.depth_renderbuffer(dimensions)
            self.draw_target = context.framebuffer([self.colour], self.depth)
            self.read_target = self.draw_target
            self.resolved = None
        self.dimensions = dimensions

    def _geometry(self, vertices):
        if self.models is not None:
            self.models.release()
            self.vertex_buffer.release()
            self.models = self.vertex_buffer = None
        if len(vertices):
            self.vertex_buffer = self.context.buffer(np.ascontiguousarray(vertices, dtype="f4").tobytes())
            self.models = self._array(self.vertex_buffer)

    def _array(self, buffer):
        return self.context.vertex_array(self.program, [(buffer, "3f 3f 3f 1f 1f 1f",
                                                         "point", "normal", "albedo", "metal", "gloss", "object_index")])

    def render(self, dimensions, frame, projection, target, camera_center, scale, extent,
               placements, geometry=None, lines=()):
        with self.context:
            if geometry is not None:
                self._geometry(geometry)
            self._framebuffer(dimensions)
            screen_w, screen_h = frame
            self.draw_target.use()
            self.context.viewport = (0, 0, *dimensions)
            self.context.enable_only(self.gl.DEPTH_TEST | self.gl.CULL_FACE)
            self.context.clear(0, 0, 0, 0)
            self.program["view"].write(np.asarray(projection, dtype="f4").tobytes())
            self.program["target"].value = tuple(map(float, target))
            self.program["camera"].value = tuple(map(float, projection[:, 2]))
            self.program["zoom"].value = (2 * scale / screen_w, 2 * scale / screen_h)
            self.program["shift"].value = (2 * camera_center[0] / screen_w - 1,
                                           1 - 2 * camera_center[1] / screen_h)
            self.program["clip_range"].value = max(4, extent * 6)
            self.program["placement"].write(np.asarray(placements, dtype="f4").tobytes())
            if self.models is not None:
                self.models.render()
            if lines:
                line_rows = [(*point, 0, 0, 1, *rgb, -1, 0, 64) for a, b, rgb in lines for point in (a, b)]
                buffer = self.context.buffer(np.asarray(line_rows, dtype="f4").tobytes())
                segments = None
                try:
                    segments = self._array(buffer)
                    segments.render(mode=self.gl.LINES)
                finally:
                    if segments is not None:
                        segments.release()
                    buffer.release()
            if self.read_target is not self.draw_target:
                self.context.copy_framebuffer(self.read_target, self.draw_target)
            rgba = self.read_target.read(components=4, alignment=1)
        width, height = dimensions
        return QImage(rgba, width, height, width * 4, QImage.Format.Format_RGBA8888_Premultiplied).mirrored(False, True)

    def close(self):
        with self.context:
            self._geometry([])
            self._release_targets()
            self.program.release()
        self.context.release()
