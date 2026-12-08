
from PIL import Image, ImageDraw

def create_icon(size, output_path):
    image = Image.new("RGB", (size, size), "#090d16")
    draw = ImageDraw.Draw(image)

    center = size // 2

    # Purple circular background
    margin = int(size * 0.12)
    draw.ellipse(
        (margin, margin, size - margin, size - margin),
        fill="#312e81"
    )

    # Central lightning symbol
    points = [
        (int(size * 0.56), int(size * 0.19)),
        (int(size * 0.35), int(size * 0.53)),
        (int(size * 0.49), int(size * 0.53)),
        (int(size * 0.42), int(size * 0.81)),
        (int(size * 0.68), int(size * 0.43)),
        (int(size * 0.53), int(size * 0.43))
    ]

    draw.polygon(points, fill="#ffffff")

    image.save(output_path, format="PNG")

    print(f"Created: {output_path}")


create_icon(192, "static/icons/icon-192.png")
create_icon(512, "static/icons/icon-512.png")
