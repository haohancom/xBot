import requests
import os
import json
import logging

logger = logging.getLogger(__name__)

class FilteredStreamManager:
    def __init__(self, bearer_token):
        self.bearer_token = bearer_token
        self.headers = {"Authorization": f"Bearer {bearer_token}"}
        self.rules_url = "https://api.twitter.com/2/tweets/search/stream/rules"
        self.stream_url = "https://api.twitter.com/2/tweets/search/stream"

    def get_rules(self):
        response = requests.get(self.rules_url, headers=self.headers)
        if response.status_code != 200:
            raise Exception(f"Cannot get rules (HTTP {response.status_code}): {response.text}")
        return response.json()

    def delete_all_rules(self, rules):
        if rules is None or "data" not in rules:
            return None

        ids = list(map(lambda rule: rule["id"], rules["data"]))
        payload = {"delete": {"ids": ids}}
        response = requests.post(self.rules_url, headers=self.headers, json=payload)
        if response.status_code != 200:
            raise Exception(f"Cannot delete rules (HTTP {response.status_code}): {response.text}")
        return response.json()

    def set_rules(self, rules_list):
        """
        Sets rules for the stream.
        rules_list: List of dictionaries like [{"value": "cat has:images", "tag": "cats with images"}]
        """
        payload = {"add": rules_list}
        response = requests.post(self.rules_url, headers=self.headers, json=payload)
        if response.status_code != 201:
            raise Exception(f"Cannot add rules (HTTP {response.status_code}): {response.text}")
        return response.json()

    def update_rules_from_users(self, users):
        """
        Constructs rules from a list of usernames.
        Note: Basic tier allows 5 rules, 512 characters each.
        We group users into chunks to fit within the character limit.
        """
        # Clean existing rules first
        current_rules = self.get_rules()
        self.delete_all_rules(current_rules)
        logger.info("Deleted existing rules.")

        if not users:
            logger.warning("No users to monitor.")
            return

        # Build rule chunks
        # Rule format: from:user1 OR from:user2 OR ...
        # Max length 512. "from:" is 5 chars. " OR " is 4 chars.
        # Average username ~15 chars.
        
        rules_payload = []
        current_chunk = []
        current_len = 0
        
        for user in users:
            part = f"from:{user}"
            part_len = len(part)
            
            # If adding this user exceeds limit (considering " OR " separator), push chunk
            # 512 is safe limit for Basic.
            if current_len + part_len + 4 > 500: 
                rule_value = " OR ".join(current_chunk)
                rules_payload.append({"value": rule_value, "tag": f"monitored_users_{len(rules_payload)}"})
                current_chunk = []
                current_len = 0
            
            current_chunk.append(part)
            current_len += part_len + 4
            
        if current_chunk:
             rule_value = " OR ".join(current_chunk)
             rules_payload.append({"value": rule_value, "tag": f"monitored_users_{len(rules_payload)}"})

        logger.info(f"Generated {len(rules_payload)} rules for {len(users)} users.")
        
        self.set_rules(rules_payload)
        logger.info("Rules set successfully.")

    def stream_connect(self):
        """
        Yields response lines from the stream.
        """
        # tweet_fields: extra data we want (e.g. created_at, author_id)
        # expansions: 'author_id' allows us to get the user object (username/name) in the same response
        params = {
            "tweet.fields": "created_at,author_id,text",
            "expansions": "author_id",
            "user.fields": "username,name"
        }
        
        response = requests.get(self.stream_url, headers=self.headers, stream=True, params=params)
        
        if response.status_code != 200:
            # Extract Rate Limit Headers
            limit = response.headers.get("x-rate-limit-limit", "N/A")
            remaining = response.headers.get("x-rate-limit-remaining", "N/A")
            reset = response.headers.get("x-rate-limit-reset", "N/A")
            
            error_msg = (
                f"Cannot connect to stream (HTTP {response.status_code}): {response.text}\n"
                f"Rate Limit Info - Limit: {limit}, Remaining: {remaining}, Reset Time: {reset}"
            )
            raise Exception(error_msg)
            
        for line in response.iter_lines():
            if line:
                yield line
