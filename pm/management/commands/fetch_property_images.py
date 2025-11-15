import requests
import time
from pathlib import Path
from urllib.parse import quote
from django.core.management.base import BaseCommand
from django.conf import settings
from pm.models import Property, PropertyImage


class Command(BaseCommand):
    help = 'Download real property images from Unsplash Source and wire into DB'

    PROPERTY_CONFIG = {
        'Skyline': {
            'slug': 'skyline',
            'keywords': 'apartment,high rise,city,skyline,india'
        },
        'baaz apartment': {
            'slug': 'baaz-apartment',
            'keywords': 'apartment,residential,building,india'
        }
    }

    def download_image(self, url, filepath, max_retries=3):
        """Download image with retries"""
        for attempt in range(max_retries):
            try:
                response = requests.get(url, timeout=30, allow_redirects=True)
                if response.status_code == 200:
                    filepath.parent.mkdir(parents=True, exist_ok=True)
                    with open(filepath, 'wb') as f:
                        f.write(response.content)
                    return True
                time.sleep(1)
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(2)
        return False

    def handle(self, *args, **options):
        media_root = Path(settings.MEDIA_ROOT)
        total_success = 0
        total_properties = 0

        for property_name, config in self.PROPERTY_CONFIG.items():
            try:
                # Case-insensitive property lookup
                property_obj = Property.objects.filter(name__iexact=property_name).first()
                if not property_obj:
                    self.stdout.write(self.style.WARNING(f'Property not found: {property_name}'))
                    continue

                total_properties += 1
                slug = config['slug']
                keywords = config['keywords']
                folder = media_root / 'property_images' / slug
                folder.mkdir(parents=True, exist_ok=True)

                # Encode keywords for URL
                encoded_keywords = quote(keywords)
                
                # Download images
                images_to_download = [
                    ('main.jpg', 1),
                    ('image1.jpg', 2),
                    ('image2.jpg', 3)
                ]
                
                downloaded = 0
                # Use Picsum Photos - free placeholder images
                base_id = hash(property_name) % 900 + 100  # Generate consistent ID per property
                for idx, (filename, sig) in enumerate(images_to_download):
                    filepath = folder / filename
                    img_id = base_id + idx
                    url = f'https://picsum.photos/id/{img_id}/1600/1067'
                    
                    if self.download_image(url, filepath):
                        downloaded += 1
                        self.stdout.write(f'  OK {filename}')
                    else:
                        self.stdout.write(self.style.WARNING(f'  FAIL {filename}'))
                    
                    time.sleep(0.3)  # Rate limiting

                # Wire to database
                set_cover = False
                if downloaded > 0:
                    # Set main image if empty
                    main_path = f'property_images/{slug}/main.jpg'
                    if not property_obj.image and (folder / 'main.jpg').exists():
                        property_obj.image.name = main_path
                        property_obj.save(update_fields=['image'])
                        set_cover = True

                    # Add gallery images (idempotent)
                    for img_file in ['image1.jpg', 'image2.jpg']:
                        if (folder / img_file).exists():
                            img_path = f'property_images/{slug}/{img_file}'
                            # Check if already exists
                            if not PropertyImage.objects.filter(property=property_obj, image=img_path).exists():
                                PropertyImage.objects.create(
                                    property=property_obj,
                                    image=img_path,
                                    caption=f'{property_name} - Gallery'
                                )

                self.stdout.write(
                    self.style.SUCCESS(
                        f'{property_name}: downloaded {downloaded}/3, set_cover={set_cover}'
                    )
                )
                total_success += downloaded

            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error processing {property_name}: {e}'))

        self.stdout.write(
            self.style.SUCCESS(
                f'\n=== Completed: {total_success} images for {total_properties} properties ==='
            )
        )
