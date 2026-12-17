from django.apps import AppConfig

class AccountsConfig(AppConfig):
    def ready(self):
        from . import mail_events  # noqa: F401  (connects the email signals)

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'
