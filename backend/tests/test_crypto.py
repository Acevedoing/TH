import base64

from app.core import crypto
from app.shared.ids import uuid7


def test_cifrado_roundtrip_y_nonce_aleatorio():
    a, b = crypto.cifrar("1.020.304.050"), crypto.cifrar("1.020.304.050")
    assert a != b
    assert a[0] == 2  # llave activa
    assert crypto.descifrar(a) == "1.020.304.050"


def test_descifra_con_llave_anterior():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    llave_1 = AESGCM(base64.b64decode(base64.b64encode(b"k" * 32)))
    nonce = b"\x00" * 12
    antiguo = bytes([1]) + nonce + llave_1.encrypt(nonce, b"dato viejo", None)
    assert crypto.descifrar(antiguo) == "dato viejo"


def test_hash_busqueda_normaliza():
    assert crypto.hash_busqueda("1.020.304-050 ") == crypto.hash_busqueda("1020304050")
    assert crypto.hash_busqueda("1020304050") != crypto.hash_busqueda("1020304051")


def test_uuid7_version_y_orden():
    ids = [uuid7() for _ in range(50)]
    assert all(u.version == 7 for u in ids)
    assert [u.int >> 80 for u in ids] == sorted(u.int >> 80 for u in ids)
