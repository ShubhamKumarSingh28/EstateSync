from django.apps import AppConfig


class PmConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'pm'

    def ready(self):
        from django.db.models.signals import post_migrate
        from django.dispatch import receiver

        @receiver(post_migrate)
        def create_groups(sender, **kwargs):
            from django.contrib.auth.models import Group
            Group.objects.get_or_create(name='MANAGER')
            Group.objects.get_or_create(name='TENANT')
