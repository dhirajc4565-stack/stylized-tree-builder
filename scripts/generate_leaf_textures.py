#!/usr/bin/env python3
"""
generate_leaf_textures.py (v3)
Generates:
  1. leaf_texture_fixed.png   — 900x900 fine painterly white leaf card (or processed custom PNG)
                                with Gaussian blur + PixelFix alpha-bleed (zero black halos).
  2. roughness_white.png      — 16x16 pure-white RoughnessMap (kills plastic sun glare).
  3. bark_stylized.png        — 512x512 matte painterly wood/birch bark with darker root gradient.
  4. single_leaf_particle.png — 128x128 alpha-bled single leaf/petal sprite for optional falling leaves.
"""

import argparse
import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


def draw_rotated_ellipse(canvas: Image.Image, cx: float, cy: float, rx: float, ry: float, angle_deg: float):
    pad = int(max(rx, ry) * 2.5) + 4
    patch = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(patch)
    d.ellipse([pad - rx, pad - ry, pad + rx, pad + ry], fill=(255, 255, 255, 255))
    patch = patch.rotate(angle_deg, resample=Image.BICUBIC, expand=False)
    canvas.alpha_composite(patch, (int(cx - pad), int(cy - pad)))


def draw_blossom_flower(canvas: Image.Image, cx: float, cy: float, radius: float, angle_deg: float):
    for p in range(5):
        a = math.radians(angle_deg + p * 72.0)
        px = cx + math.cos(a) * radius * 0.55
        py = cy + math.sin(a) * radius * 0.55
        draw_rotated_ellipse(canvas, px, py, radius * 0.46, radius * 0.32, -(angle_deg + p * 72.0))


def draw_maple_leaf(canvas: Image.Image, cx: float, cy: float, size: float, angle_deg: float):
    lobes = [
        (0.0, 0.54, 0.28, 0.0),
        (-0.36, 0.36, 0.22, 48.0),
        (0.36, 0.36, 0.22, -48.0),
    ]
    base_rad = math.radians(angle_deg)
    for ox, rx_f, ry_f, rel_deg in lobes:
        lx = cx + ox * size * math.cos(base_rad)
        ly = cy + ox * size * math.sin(base_rad)
        draw_rotated_ellipse(canvas, lx, ly, size * rx_f, size * ry_f, angle_deg + rel_deg)


def generate_preset_leaf_cluster(preset: str, size: int = 900, seed: int = 42) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    center = size / 2.0
    max_r = size * 0.37

    if preset == "oval":
        count = 82
        for _ in range(count):
            r = max_r * (rng.random() ** 0.62)
            theta = rng.uniform(0, 2 * math.pi)
            cx = center + r * math.cos(theta)
            cy = center + r * math.sin(theta)
            edge_factor = 1.0 - 0.28 * (r / max_r)
            rx = rng.uniform(size * 0.032, size * 0.062) * edge_factor
            ry = rx * rng.uniform(0.42, 0.62)
            outward_deg = -math.degrees(theta) + rng.uniform(-32, 32)
            draw_rotated_ellipse(img, cx, cy, rx, ry, outward_deg)

    elif preset == "blossom":
        count = 46
        for _ in range(count):
            r = max_r * (rng.random() ** 0.60)
            theta = rng.uniform(0, 2 * math.pi)
            cx = center + r * math.cos(theta)
            cy = center + r * math.sin(theta)
            rad = rng.uniform(size * 0.032, size * 0.056)
            draw_blossom_flower(img, cx, cy, rad, rng.uniform(0, 360))

    elif preset == "maple":
        count = 50
        for _ in range(count):
            r = max_r * (rng.random() ** 0.62)
            theta = rng.uniform(0, 2 * math.pi)
            cx = center + r * math.cos(theta)
            cy = center + r * math.sin(theta)
            sz = rng.uniform(size * 0.048, size * 0.082)
            outward_deg = -math.degrees(theta) + rng.uniform(-28, 28)
            draw_maple_leaf(img, cx, cy, sz, outward_deg)

    elif preset == "willow":
        count = 78
        for _ in range(count):
            r = max_r * (rng.random() ** 0.62)
            theta = rng.uniform(0, 2 * math.pi)
            cx = center + r * math.cos(theta)
            cy = center + r * math.sin(theta)
            rx = rng.uniform(size * 0.052, size * 0.092)
            ry = rx * rng.uniform(0.18, 0.28)
            angle = rng.uniform(-110, -70) + rng.uniform(-22, 22)
            draw_rotated_ellipse(img, cx, cy, rx, ry, angle)
    else:
        raise ValueError(f"Unknown preset '{preset}'. Choose from: oval, blossom, maple, willow.")

    return img


def generate_single_leaf_particle(preset: str, size: int = 128) -> Image.Image:
    """Generates a single clean white leaf/petal sprite for optional falling-leaf ParticleEmitters."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    c = size / 2.0
    if preset == "blossom":
        # Single delicate sakura petal
        draw_rotated_ellipse(img, c, c, size * 0.28, size * 0.18, 25.0)
    elif preset == "maple":
        draw_maple_leaf(img, c, c, size * 0.36, 15.0)
    elif preset == "willow":
        draw_rotated_ellipse(img, c, c, size * 0.36, size * 0.10, 30.0)
    else:
        draw_rotated_ellipse(img, c, c, size * 0.32, size * 0.17, 25.0)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
    img = make_image_white(img)
    return alpha_bleed_pixelfix(img, iterations=12)


def generate_stylized_bark(size: int = 512, birch: bool = False, seed: int = 42) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGB", (size, size), (205, 200, 190) if birch else (102, 74, 54))
    draw = ImageDraw.Draw(img)

    for y in range(size):
        t = 1.0 - (y / float(size - 1))
        if birch:
            r = int(165 + 48 * t)
            g = int(160 + 46 * t)
            b = int(152 + 42 * t)
        else:
            r = int(64 + 44 * (t ** 0.7))
            g = int(46 + 32 * (t ** 0.7))
            b = int(35 + 24 * (t ** 0.7))
        draw.line([(0, y), (size, y)], fill=(r, g, b))

    if birch:
        for _ in range(90):
            x = rng.randint(0, size)
            y = rng.randint(0, size)
            w = rng.randint(18, 65)
            h = rng.randint(3, 8)
            c = rng.randint(55, 95)
            draw.rounded_rectangle([x - w // 2, y - h // 2, x + w // 2, y + h // 2], radius=3, fill=(c, c - 3, c - 6))
    else:
        for _ in range(180):
            x = rng.randint(0, size)
            y = rng.randint(0, size)
            w = rng.randint(4, 16)
            h = rng.randint(35, 130)
            if rng.random() < 0.62:
                col = (rng.randint(46, 68), rng.randint(33, 49), rng.randint(25, 38))
            else:
                col = (rng.randint(112, 134), rng.randint(84, 102), rng.randint(62, 78))
            draw.rounded_rectangle([x - w // 2, y - h // 2, x + w // 2, y + h // 2], radius=w // 2, fill=col)

    return img.filter(ImageFilter.GaussianBlur(radius=1.2))


def make_image_white(img: Image.Image) -> Image.Image:
    rgba = img.convert("RGBA")
    _, _, _, a = rgba.split()
    white = Image.new("L", rgba.size, 255)
    return Image.merge("RGBA", (white, white, white, a))


def alpha_bleed_pixelfix(img: Image.Image, iterations: int = 20) -> Image.Image:
    rgba = img.convert("RGBA")
    if HAS_NUMPY:
        arr = np.array(rgba, dtype=np.uint8)
        rgb = arr[:, :, :3].astype(np.float32)
        alpha = arr[:, :, 3]
        valid = alpha > 0

        for _ in range(iterations):
            if np.all(valid):
                break
            acc = np.zeros_like(rgb)
            cnt = np.zeros(alpha.shape, dtype=np.float32)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    shifted_v = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
                    shifted_rgb = np.roll(np.roll(rgb, dy, axis=0), dx, axis=1)
                    if dy == 1:
                        shifted_v[0, :] = False
                    elif dy == -1:
                        shifted_v[-1, :] = False
                    if dx == 1:
                        shifted_v[:, 0] = False
                    elif dx == -1:
                        shifted_v[:, -1] = False

                    mask = shifted_v & (~valid)
                    acc[mask] += shifted_rgb[mask]
                    cnt[mask] += 1.0

            fill_mask = cnt > 0
            if not np.any(fill_mask):
                break
            rgb[fill_mask] = acc[fill_mask] / cnt[fill_mask, None]
            valid[fill_mask] = True

        out = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), alpha])
        return Image.fromarray(out, mode="RGBA")

    r, g, b, a = rgba.split()
    px_r, px_g, px_b, px_a = r.load(), g.load(), b.load(), a.load()
    w, h = rgba.size
    for y in range(h):
        for x in range(w):
            if px_a[x, y] == 0:
                px_r[x, y] = 255
                px_g[x, y] = 255
                px_b[x, y] = 255
    return Image.merge("RGBA", (r, g, b, a))


def main():
    parser = argparse.ArgumentParser(description="Generate or alpha-fix stylized leaf, bark & particle textures for Roblox.")
    parser.add_argument("--preset", default="oval", choices=["oval", "blossom", "maple", "willow"])
    parser.add_argument("--input", default=None, help="Optional path to a custom transparent leaf PNG.")
    parser.add_argument("--make-white", dest="make_white", action="store_true", default=True)
    parser.add_argument("--keep-color", dest="make_white", action="store_false")
    parser.add_argument("--blur", type=float, default=1.8)
    parser.add_argument("--birch-bark", action="store_true", default=False)
    parser.add_argument("--size", type=int, default=900)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)

    if args.input:
        img = Image.open(args.input).convert("RGBA")
        if args.make_white:
            img = make_image_white(img)
        stem = "leaf_custom_fixed.png"
    else:
        img = generate_preset_leaf_cluster(args.preset, size=args.size, seed=args.seed)
        stem = f"leaf_{args.preset}_fixed.png"

    if args.blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=args.blur))
        if args.make_white:
            img = make_image_white(img)

    img = alpha_bleed_pixelfix(img, iterations=20)

    leaf_path = os.path.join(args.out_dir, "leaf_texture_fixed.png")
    named_path = os.path.join(args.out_dir, stem)
    img.save(leaf_path, "PNG")
    if named_path != leaf_path:
        img.save(named_path, "PNG")

    rough_path = os.path.join(args.out_dir, "roughness_white.png")
    Image.new("RGB", (16, 16), (255, 255, 255)).save(rough_path, "PNG")

    bark_path = os.path.join(args.out_dir, "bark_stylized.png")
    generate_stylized_bark(size=512, birch=args.birch_bark, seed=args.seed).save(bark_path, "PNG")

    particle_path = os.path.join(args.out_dir, "single_leaf_particle.png")
    generate_single_leaf_particle(args.preset, size=128).save(particle_path, "PNG")

    print(f"Saved alpha-bled leaf texture:  {leaf_path}")
    print(f"Saved matte roughness map:      {rough_path}")
    print(f"Saved stylized bark texture:    {bark_path}")
    print(f"Saved single leaf particle PNG: {particle_path}")


if __name__ == "__main__":
    main()
