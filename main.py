import os
import json
import logging
import time
import sys
from dotenv import load_dotenv
from lark_client import LarkClient
from filtered_stream import FilteredStreamManager

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("FilteredStreamMain")

# Load Environment Variables
load_dotenv()

# Config
X_BEARER_TOKEN = os.getenv("X_BEARER_TOKEN")
LARK_APP_ID = os.getenv("LARK_APP_ID")
LARK_APP_SECRET = os.getenv("LARK_APP_SECRET")
# LARK_RECEIVE_ID and LARK_RECEIVE_ID_TYPE are now replaced by lark_targets.json
CONFIG_FILE = "config.json"
TARGETS_FILE = "lark_targets.json"

def load_users():
    if not os.path.exists(CONFIG_FILE):
        logger.error(f"{CONFIG_FILE} not found.")
        return []
    try:
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
            return data.get("users", [])
    except Exception as e:
        logger.error(f"Error loading config: {e}", exc_info=True)
        return []

def load_lark_targets():
    if not os.path.exists(TARGETS_FILE):
        logger.warning(f"{TARGETS_FILE} not found. Notifications might not work.")
        return []
    try:
        with open(TARGETS_FILE, "r") as f:
            data = json.load(f)
            # Validate structure
            valid_targets = [t for t in data if "id" in t and "type" in t]
            return valid_targets
    except Exception as e:
        logger.error(f"Error loading lark targets: {e}", exc_info=True)
        return []

def main():
    if not X_BEARER_TOKEN:
        logger.error("X_BEARER_TOKEN is missing in .env")
        return

    logger.info("Starting X Filtered Stream Monitor...")

    # Initialize Clients
    stream_manager = FilteredStreamManager(X_BEARER_TOKEN)
    lark_client = LarkClient(LARK_APP_ID, LARK_APP_SECRET)

    # Load Users and Targets
    users = load_users()
    targets = load_lark_targets()
    
    if not users:
        logger.error("No users found in config.json. Exiting.")
        return
        
    if not targets:
        logger.warning("No Lark targets found in lark_targets.json. Messages will not be sent.")
    
    logger.info(f"Monitoring {len(users)} users: {users}")
    logger.info(f"Broadcasting to {len(targets)} Lark targets.")
    
    try:
        stream_manager.update_rules_from_users(users)
    except Exception as e:
        logger.error(f"Failed to update rules: {e}", exc_info=True)
        return

    # Connect to Stream
    logger.info("Connecting to stream...")
    
    retry_count = 0
    while True:
        try:
            for line in stream_manager.stream_connect():
                retry_count = 0 # Reset retry on success
                try:
                    data = json.loads(line)
                    
                    # Handle Keep-Alive signal (empty lines or specific messages)
                    if not data: 
                        continue
                        
                    if "data" in data:
                        tweet = data["data"]
                        includes = data.get("includes", {})
                        users_map = {u["id"]: u for u in includes.get("users", [])}
                        
                        author_id = tweet.get("author_id")
                        author_info = users_map.get(author_id, {})
                        author_name = author_info.get("name", "Unknown")
                        author_username = author_info.get("username", "Unknown")
                        
                        logger.info(f"New Tweet from @{author_username}: {tweet['text'][:50]}...")
                        
                        # Construct Message
                        tweet_url = f"https://twitter.com/{author_username}/status/{tweet['id']}"
                        msg_content = (
                            f"🚨 New Tweet from {author_name} (@{author_username})\n\n"
                            f"{tweet['text']}\n\n"
                            f"🔗 {tweet_url}"
                        )
                        
                        # Send to Lark (Broadcast)
                        for target in targets:
                            try:
                                lark_client.send_message(target["id"], target["type"], msg_content)
                            except Exception as e:
                                logger.error(f"Failed to send to target {target}: {e}", exc_info=True)
                        
                except json.JSONDecodeError:
                    pass # Ignore parse errors
                except Exception as e:
                    logger.error(f"Error processing tweet: {e}", exc_info=True)

        except Exception as e:
            logger.error(f"Stream disconnected: {e}", exc_info=True)
            retry_count += 1
            
            # Special handling for TooManyConnections (HTTP 429)
            # Server needs time to detect the disconnect of the previous zombie connection.
            error_str = str(e)
            if "TooManyConnections" in error_str or "429" in error_str:
                wait_time = 60 + (retry_count * 5) # Start with 60s, increase slightly
                logger.warning(f"Too many connections detected. Waiting {wait_time}s for server to clear old connection...")
                
                # Log Rate Limit details if available in the error message
                if "Rate Limit Info" in error_str:
                    logger.warning(f"RATE LIMIT DETAILS: {error_str.split('Rate Limit Info -')[1].strip()}")
            else:
                wait_time = min(2 ** retry_count, 60) # Standard exponential backoff
                
            logger.info(f"Reconnecting in {wait_time} seconds...")
            time.sleep(wait_time)

if __name__ == "__main__":
    main()
