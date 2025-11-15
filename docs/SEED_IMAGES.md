# Seeding Property Images

## Quick Start

1. Install dependency:
```bash
pip install requests
```

2. Run the command:
```bash
python manage.py fetch_property_images
```

3. Verify in admin or UI that properties now have images.

## What It Does

- Downloads 3 high-quality images per property from Unsplash Source (no API key needed)
- Saves to `media/property_images/<slug>/` (main.jpg, image1.jpg, image2.jpg)
- Sets main.jpg as Property.image if empty
- Creates PropertyImage records for gallery images
- Idempotent: safe to re-run

## Legal

Images from Unsplash Source are free to use. Attribution optional for demo projects.
