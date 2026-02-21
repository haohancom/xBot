# X Filtered Stream Monitor

This project uses the X (Twitter) API V2 **Filtered Stream** endpoint to monitor tweets from a specific list of users in real-time and pushes notifications to Lark (Feishu).

## Prerequisites

- **Paid X Developer Account**: Requires Basic Tier ($100/mo) or higher to use the Filtered Stream API.
- **Lark App**: For receiving notifications.

## Setup

1.  **Install Dependencies**:
    ```bash
    cd xFilteredStream
    pip install -r requirements.txt
    ```

2.  **Configuration**:
    - Copy `.env.example` to `.env`:
      ```bash
      cp .env.example .env
      ```
    - Edit `.env` and fill in:
      - `X_BEARER_TOKEN`: Your X API Bearer Token.
      - `LARK_APP_ID` & `LARK_APP_SECRET`: Lark App credentials.
      - `LARK_RECEIVE_ID`: Lark User/Group ID.

3.  **Define Target Users**:
    - Edit `config.json` to list the usernames you want to monitor:
      ```json
      {
          "users": [
              "realDonaldTrump",
              "ElonMusk",
              "NASA"
          ]
      }
      ```

## Usage

Run the monitor:
```bash
python main.py
```

The script will:
1.  Read the user list from `config.json`.
2.  Automatically update the X Filtered Stream rules (deleting old ones and creating new `from:user` rules).
3.  Connect to the persistent stream.
4.  Push new tweets to Lark immediately.

## Note
- If you see `403 Forbidden` errors, ensure your X Developer Account has the necessary access level (Basic Tier+). Free Tier does not support Filtered Stream.
