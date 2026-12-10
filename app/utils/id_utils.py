import base64

def encode_id(id):
    """
    Codifica un número entero como string Base64 seguro para URL.
    """
    if not isinstance(id, int):
        raise ValueError("El ID debe ser un número entero.")
    return base64.urlsafe_b64encode(str(id).encode()).decode().rstrip("=")  # quitamos "=" opcional

def decode_id(encoded):
    """
    Decodifica un string Base64 a número entero.
    """
    try:
        # Asegura padding correcto antes de decodificar
        padded = encoded + '=' * (-len(encoded) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode()).decode()
        return int(decoded)
    except (ValueError, TypeError, base64.binascii.Error):
        return None