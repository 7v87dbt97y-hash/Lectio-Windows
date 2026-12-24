"""Only serve the app credential to the current Windows user."""
import psutil
import sys

def same_user_client(address):
    if sys.platform == "darwin":
        from . import mac_peer
        return mac_peer.same_user_client(address)
    if not address or address[0] != '127.0.0.1':
        return False
    try:
        owner = psutil.Process().username()
        return any(c.pid and c.laddr == address[:2] and c.status == psutil.CONN_ESTABLISHED
                   and psutil.Process(c.pid).username() == owner
                   for c in psutil.net_connections(kind='tcp4'))
    except (OSError, psutil.Error):
        return False
