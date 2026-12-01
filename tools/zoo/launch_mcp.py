"""Launch the official Zoo MCP without storing a plaintext token in the repo."""

import os
from pathlib import Path


def load_local_token() -> bool:
    token_file = Path(os.environ["LOCALAPPDATA"]) / "CES2026" / "ZooMcp" / "token.dpapi"
    if token_file.exists():
        try:
            import win32crypt

            encrypted = bytes.fromhex(token_file.read_text(encoding="ascii").strip())
            decrypted = win32crypt.CryptUnprotectData(encrypted, None, None, None, 0)[1]
            token = decrypted.decode("utf-16-le").strip()
            if not token:
                raise ValueError("empty token")
            os.environ["ZOO_API_TOKEN"] = token
            os.environ["KITTYCAD_API_TOKEN"] = token
        except Exception:
            raise SystemExit("Cannot read the local Zoo credential. Run Set-ZooToken.cmd again.") from None
    return bool(
        os.environ.get("ZOO_API_TOKEN")
        or os.environ.get("KITTYCAD_API_TOKEN")
        or os.environ.get("ZOO_TOKEN")
    )


if __name__ == "__main__":
    raise SystemExit("Zoo MCP is disabled: the user requires CAD with no usage charges. Use local FreeCAD.")
    load_local_token()
    # Import after loading the credential: Zoo captures its environment at import.
    from zoo_mcp.server import main

    main()
