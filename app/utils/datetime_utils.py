from flask import current_app
from datetime import datetime, timezone
import pytz

def get_local_datetime():
    try:
        tz_name = current_app.config.get('TIMEZONE', 'UTC')  # Usa UTC como predeterminado
        local_tz = pytz.timezone(tz_name)
        utc_now = datetime.now(timezone.utc)
        local_time = utc_now.astimezone(local_tz)
        return local_time
    except Exception as e:
        current_app.logger.error(f"Error al obtener la hora local: {e}")
        raise