from app.mcp_server.supabase_client import create_client
from dotenv import load_dotenv
from getpass import getpass
import os
import sys

def main():
    load_dotenv()

    supabase = create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_KEY"]
    )

    # Login
    response = supabase.auth.sign_in_with_password({
        "email": "arjun@example.com",
        "password": getpass("Enter password: ")
    })

    if "--show-token" in sys.argv:
        if not response.session:
            raise SystemExit("Login did not return a session.")
        print(response.session.access_token)
        return

    # Fetch employees
    result = supabase.table("employees").select(
        "employee_code, full_name"
    ).execute()

    print(result.data)


if __name__ == '__main__':
    main()
