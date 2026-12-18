import math
import os
import struct
import zlib


def chunk(tag, data):
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def write_png(path, w, h, buf):
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def composite(buf, w, x, y, color, alpha=1.0):
    if x < 0 or y < 0 or x >= w or y >= w:
        return
    i = (y * w + x) * 4
    r, g, b, a = buf[i], buf[i + 1], buf[i + 2], buf[i + 3]
    sa = color[3] * alpha / 255.0
    da = a / 255.0
    oa = sa + da * (1 - sa)
    if oa <= 0:
        return
    buf[i] = int((color[0] * sa + r * da * (1 - sa)) / oa)
    buf[i + 1] = int((color[1] * sa + g * da * (1 - sa)) / oa)
    buf[i + 2] = int((color[2] * sa + b * da * (1 - sa)) / oa)
    buf[i + 3] = int(oa * 255)


def fill_rect(buf, w, x, y, rw, rh, color, alpha=1.0):
    x0, x1 = max(0, int(x)), min(w, int(x + rw))
    y0, y1 = max(0, int(y)), min(w, int(y + rh))
    for yy in range(y0, y1):
        for xx in range(x0, x1):
            composite(buf, w, xx, yy, color, alpha)


def fill_circle(buf, w, cx, cy, r, color, alpha=1.0):
    x0, x1 = max(0, int(cx - r)), min(w, int(cx + r) + 1)
    y0, y1 = max(0, int(cy - r)), min(w, int(cy + r) + 1)
    r2 = r * r
    for y in range(y0, y1):
        for x in range(x0, x1):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            if dx * dx + dy * dy <= r2:
                composite(buf, w, x, y, color, alpha)


def stroke_circle(buf, w, cx, cy, radius, thickness, color, alpha=1.0, a0=0.0, a1=math.tau):
    x0, x1 = max(0, int(cx - radius - thickness)), min(w, int(cx + radius + thickness) + 1)
    y0, y1 = max(0, int(cy - radius - thickness)), min(w, int(cy + radius + thickness) + 1)
    lo, hi = radius - thickness / 2, radius + thickness / 2
    for y in range(y0, y1):
        for x in range(x0, x1):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            d = math.hypot(dx, dy)
            if lo <= d <= hi:
                ang = math.atan2(-dy, dx)
                if ang < 0:
                    ang += math.tau
                if a0 <= ang <= a1:
                    composite(buf, w, x, y, color, alpha)


def fill_round_rect(buf, w, x, y, rw, rh, r, color, alpha=1.0):
    r = min(r, rw / 2, rh / 2)
    fill_rect(buf, w, x + r, y, rw - 2 * r, rh, color, alpha)
    fill_rect(buf, w, x, y + r, rw, rh - 2 * r, color, alpha)
    fill_circle(buf, w, x + r, y + r, r, color, alpha)
    fill_circle(buf, w, x + rw - r, y + r, r, color, alpha)
    fill_circle(buf, w, x + r, y + rh - r, r, color, alpha)
    fill_circle(buf, w, x + rw - r, y + rh - r, r, color, alpha)


def rounded_stroke(buf, w, x, y, rw, rh, r, thickness, color, alpha=1.0):
    fill_rect(buf, w, x + r, y, rw - 2 * r, thickness, color, alpha)
    fill_rect(buf, w, x + r, y + rh - thickness, rw - 2 * r, thickness, color, alpha)
    fill_rect(buf, w, x, y + r, thickness, rh - 2 * r, color, alpha)
    fill_rect(buf, w, x + rw - thickness, y + r, thickness, rh - 2 * r, color, alpha)
    for cx, cy in (
        (x + r, y + r),
        (x + rw - r, y + r),
        (x + r, y + rh - r),
        (x + rw - r, y + rh - r),
    ):
        stroke_circle(buf, w, cx, cy, r, thickness, color, alpha, 0, math.tau)


def scene(w, h, scale, ox, oy):
    buf = bytearray(w * h * 4)

    for y in range(h):
        vy = (y + 0.5) / h * 2048
        t = vy / 2048
        t = t * t * (3 - 2 * t)
        r = int(6 + (11 - 6) * t)
        g = int(13 + (27 - 13) * t)
        b = int(26 + (52 - 26) * t)
        for x in range(w):
            vx = (x + 0.5) / w * 2048
            dx = vx - 1024
            dy = vy - 1250
            d = math.hypot(dx, dy)
            glow = max(0.0, 1 - d / 1250) ** 2
            i = (y * w + x) * 4
            buf[i] = min(255, int(r + glow * 22))
            buf[i + 1] = min(255, int(g + glow * 58))
            buf[i + 2] = min(255, int(b + glow * 86))
            buf[i + 3] = 255

    def tx(x):
        return ox + x * scale

    def ty(y):
        return oy + y * scale

    arc_cx, arc_cy = 1024, 790
    for radius, width, alpha in ((400, 30, 0.55), (590, 36, 0.72), (760, 44, 0.92)):
        stroke_circle(
            buf,
            w,
            tx(arc_cx),
            ty(arc_cy),
            radius * scale,
            width * scale,
            (56, 189, 248, 255),
            alpha,
            math.radians(18),
            math.radians(162),
        )

    bx, by = tx(1024), ty(700)
    for r, alpha in ((300, 0.05), (210, 0.08), (140, 0.12)):
        fill_circle(buf, w, bx, by, r * scale, (56, 189, 248, 255), alpha)
    fill_circle(buf, w, bx, by, 92 * scale, (224, 242, 254, 255), 1.0)
    fill_circle(buf, w, bx, by, 44 * scale, (56, 189, 248, 255), 1.0)

    fill_round_rect(
        buf,
        w,
        tx(500),
        ty(1360),
        1048 * scale,
        620 * scale,
        74 * scale,
        (12, 27, 46, 255),
        1.0,
    )

    rounded_stroke(
        buf,
        w,
        tx(500),
        ty(1360),
        1048 * scale,
        620 * scale,
        74 * scale,
        34 * scale,
        (56, 189, 248, 255),
        0.95,
    )

    fill_round_rect(
        buf,
        w,
        tx(470),
        ty(1310),
        1108 * scale,
        110 * scale,
        40 * scale,
        (18, 43, 72, 255),
        1.0,
    )
    rounded_stroke(
        buf,
        w,
        tx(470),
        ty(1310),
        1108 * scale,
        110 * scale,
        40 * scale,
        20 * scale,
        (56, 189, 248, 255),
        0.7,
    )

    fill_round_rect(
        buf,
        w,
        tx(872),
        ty(1540),
        304 * scale,
        440 * scale,
        44 * scale,
        (5, 11, 20, 255),
        1.0,
    )
    rounded_stroke(
        buf,
        w,
        tx(872),
        ty(1540),
        304 * scale,
        440 * scale,
        44 * scale,
        22 * scale,
        (30, 74, 107, 255),
        0.9,
    )

    fill_rect(buf, w, tx(1008), ty(1600), 32 * scale, 340 * scale, (30, 74, 107, 255), 0.8)
    fill_circle(buf, w, tx(1088), ty(1750), 20 * scale, (245, 158, 11, 255), 1.0)

    for vx in (610, 1350):
        fill_round_rect(
            buf,
            w,
            tx(vx),
            ty(1580),
            120 * scale,
            260 * scale,
            24 * scale,
            (10, 22, 40, 255),
            1.0,
        )
        rounded_stroke(
            buf,
            w,
            tx(vx),
            ty(1580),
            120 * scale,
            260 * scale,
            24 * scale,
            14 * scale,
            (30, 74, 107, 255),
            0.7,
        )

    return buf


def downsample(src, sw, sh, dw, dh):
    dst = bytearray(dw * dh * 4)
    for y in range(dh):
        sy0 = int(y * sh / dh)
        sy1 = max(sy0 + 1, int((y + 1) * sh / dh))
        for x in range(dw):
            sx0 = int(x * sw / dw)
            sx1 = max(sx0 + 1, int((x + 1) * sw / dw))
            r = g = b = a = 0
            n = 0
            for sy in range(sy0, sy1):
                base = sy * sw * 4
                for sx in range(sx0, sx1):
                    i = base + sx * 4
                    r += src[i]
                    g += src[i + 1]
                    b += src[i + 2]
                    a += src[i + 3]
                    n += 1
            i = (y * dw + x) * 4
            dst[i] = r // n
            dst[i + 1] = g // n
            dst[i + 2] = b // n
            dst[i + 3] = a // n
    return dst


os.makedirs("assets", exist_ok=True)

big = scene(2048, 2048, 1.0, 0, 0)
icon = downsample(big, 2048, 2048, 1024, 1024)
write_png("assets/icon-only.png", 1024, 1024, icon)

splash_scale = 1900 / 2048
splash_off = (2732 - 2048 * splash_scale) / 2
splash_big = scene(2732, 2732, splash_scale, splash_off, splash_off)
rounded_stroke(
    splash_big,
    2732,
    splash_off - 14,
    splash_off - 14,
    2048 * splash_scale + 28,
    2048 * splash_scale + 28,
    90 * splash_scale + 14,
    18,
    (56, 189, 248, 255),
    0.35,
)
write_png("assets/splash.png", 2732, 2732, splash_big)

print("assets/icon-only.png", os.path.getsize("assets/icon-only.png"))
print("assets/splash.png", os.path.getsize("assets/splash.png"))