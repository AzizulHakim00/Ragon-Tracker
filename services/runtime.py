"""Startup helpers shared by source and frozen Windows distributions."""
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

import config


def load_setup_profile():
    """Read installer suggestions. This never substitutes for in-app consent."""
    path = Path(config.APP_DATA_DIR) / 'onboarding.json'
    try:
        if path.stat().st_size > 8192:
            return {}
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            return {}
        result = {}
        for key, limit in (('university_name', 160), ('display_name', 100)):
            value = data.get(key)
            if isinstance(value, str):
                result[key] = ' '.join(value.split())[:limit]
        return result
    except (OSError, ValueError):
        return {}


def configure_logging():
    config.ensure_app_storage()
    folder = Path(config.APP_DATA_DIR) / 'logs'
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / 'app.log', maxBytes=1_000_000, backupCount=2, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s'))
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    return logger


def load_stylesheet():
    return (Path(config.BASE_DIR) / 'assets' / 'styles' / 'styles.qss').read_text(encoding='utf-8')
