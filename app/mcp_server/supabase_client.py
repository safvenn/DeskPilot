from supabase import Client
from supabase_utils.http.adapters.httpx import HttpxSession
import httpx


def create_client(url: str, key: str) -> Client:
    return Client.create(url, key, HttpxSession(httpx.Client()))
