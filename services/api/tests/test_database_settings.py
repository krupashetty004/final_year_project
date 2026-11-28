import unittest
from alembic.config import Config
from app.core.config import Settings

class DatabaseSettingsTests(unittest.TestCase):
    def test_alembic_config_preserves_encoded_url(self):
        original='postgresql+psycopg://user:encoded%40password@example.invalid/db?sslmode=require'
        config=Config(); config.set_main_option('sqlalchemy.url',original.replace('%','%%'))
        self.assertEqual(config.get_main_option('sqlalchemy.url'),original)
    def test_placeholder_rejected_in_production(self):
        with self.assertRaises(ValueError): Settings(API_ENV='production',JWT_SECRET='change-me-in-production-use-64-char-random-secret',_env_file=None)
