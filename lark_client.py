import requests
import time
import logging
import json

logger = logging.getLogger(__name__)

class LarkClient:
    def __init__(self, app_id, app_secret):
        self.app_id = app_id
        self.app_secret = app_secret
        self.token = None
        self.token_expires_at = 0

    def _get_tenant_access_token(self):
        """Gets or refreshes the tenant access token."""
        if self.token and time.time() < self.token_expires_at - 60:
            return self.token

        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }
        try:
            response = requests.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            
            if data.get("code") != 0:
                logger.error(f"Failed to get Lark token: {data}")
                raise Exception(f"Lark Auth Error: {data.get('msg')}")
                
            self.token = data["tenant_access_token"]
            # Set expiration slightly before actual expiration (usually 7200s)
            self.token_expires_at = time.time() + data["expire"]
            logger.info("Refreshed Lark tenant access token")
            return self.token
        except Exception as e:
            logger.error(f"Error getting Lark token: {e}", exc_info=True)
            raise

    def send_message(self, receive_id, receive_id_type, content):
        """
        Sends a text message to a user or chat.
        :param receive_id: The ID of the receiver (chat_id, open_id, etc.)
        :param receive_id_type: chat_id, open_id, user_id, email
        :param content: The text content to send
        """
        token = self._get_tenant_access_token()
        url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type={receive_id_type}"
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8"
        }
        
        msg_content = {
            "text": content
        }
        
        payload = {
            "receive_id": receive_id,
            "msg_type": "text",
            "content": json.dumps(msg_content)
        }

        try:
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
            if data.get("code") != 0:
                logger.error(f"Failed to send Lark message: {data}")
            else:
                logger.info(f"Message sent to {receive_id}")
        except Exception as e:
            logger.error(f"Error sending Lark message: {e}", exc_info=True)
