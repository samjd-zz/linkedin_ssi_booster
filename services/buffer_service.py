"""
Buffer GraphQL API Service
Handles all communication with Buffer's beta GraphQL API.
Endpoint: https://api.buffer.com
Docs: https://developers.buffer.com
"""

import requests
import logging
import re
from typing import Any, Optional
from services.performance import timed_stage
from services.shared import X_CHAR_LIMIT, X_URL_CHARS

logger = logging.getLogger(__name__)

BUFFER_API = "https://api.buffer.com"
_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)


class BufferQueueFullError(RuntimeError):
    """Raised when the Buffer scheduled-post queue limit has been reached."""
    pass


class BufferAuthenticationError(RuntimeError):
    """Raised when Buffer rejects the configured API token."""
    pass


class BufferRateLimitError(RuntimeError):
  """Raised when Buffer API responds with HTTP 429 rate limiting."""
  pass


class BufferChannelNotConnectedError(RuntimeError):
  """Raised when a requested social channel is not connected in Buffer."""
  pass


class BufferService:
    headers: dict[str, str | bytes]

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("BUFFER_API_KEY is required. Get it from: https://publish.buffer.com/settings/api")
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    @timed_stage(logger, "buffer.graphql")
    def _query(self, query: str, variables: Optional[dict] = None) -> dict:
        """Execute a GraphQL query/mutation against Buffer API."""
        import json as _json
        payload: dict[str, Any] = {"query": query}
        if variables:
            payload["variables"] = variables
        logger.debug("Buffer API request variables: %s", _json.dumps(variables, indent=2))
        response = requests.post(BUFFER_API, headers=self.headers, json=payload)
        logger.debug("Buffer API raw response [%s]: %s", response.status_code, response.text)
        if not response.ok:
            logger.error(f"Buffer API {response.status_code}: {response.text}")
            if response.status_code in (401, 403):
                raise BufferAuthenticationError(
                    "Buffer authentication failed (HTTP "
                    f"{response.status_code}). Refresh BUFFER_API_KEY."
                )
            if response.status_code == 429:
                retry_window = ""
                detail = "Too many requests from this client. Please try again later."
                try:
                    err_data = response.json()
                    errs = err_data.get("errors") or []
                    if errs:
                        first = errs[0]
                        detail = first.get("message", detail)
                        retry_window = first.get("extensions", {}).get("window", "")
                except ValueError:
                    # Non-JSON body; keep default detail.
                    pass
                if retry_window:
                    raise BufferRateLimitError(f"{detail} Retry window: {retry_window}.")
                raise BufferRateLimitError(detail)
            response.raise_for_status()
        data = response.json()
        if "errors" in data:
            raise RuntimeError(f"Buffer API error: {data['errors']}")
        return data.get("data", {})

    def get_organization_id(self) -> str:
        """Return the first organization ID from the account."""
        query = """
        query GetOrg {
          account {
            organizations {
              id
            }
          }
        }
        """
        data = self._query(query)
        orgs = data.get("account", {}).get("organizations", [])
        if not orgs:
            raise RuntimeError("No organizations found in Buffer account.")
        return orgs[0]["id"]

    @timed_stage(logger, "buffer.channel_discovery")
    def get_channels(self) -> list:
        """Get all connected social channels using the current top-level channels query."""
        org_id = self.get_organization_id()
        query = """
        query GetChannels($orgId: OrganizationId!) {
          channels(input: { organizationId: $orgId }) {
            id
            name
            service
          }
        }
        """
        data = self._query(query, variables={"orgId": org_id})
        return data.get("channels", [])

    def get_linkedin_channel_id(self) -> Optional[str]:
        """Find the LinkedIn personal profile channel ID."""
        channels = self.get_channels()
        for ch in channels:
            if ch.get("service") == "linkedin":
                logger.info(f"Found LinkedIn channel: {ch['name']} (id: {ch['id']})")
                return ch["id"]
        raise BufferChannelNotConnectedError("No LinkedIn channel found in Buffer. Connect your LinkedIn profile first.")

    def get_x_channel_id(self) -> Optional[str]:
        """Find the X (Twitter) channel ID."""
        channels = self.get_channels()
        for ch in channels:
            if ch.get("service") == "twitter":
                logger.info(f"Found X channel: {ch['name']} (id: {ch['id']})")
                return ch["id"]
        raise BufferChannelNotConnectedError("No X channel found in Buffer. Connect your X profile first.")

    def get_bluesky_channel_id(self) -> Optional[str]:
        """Find the Bluesky channel ID."""
        channels = self.get_channels()
        for ch in channels:
            if ch.get("service") == "bluesky":
                logger.info(f"Found Bluesky channel: {ch['name']} (id: {ch['id']})")
                return ch["id"]
        raise BufferChannelNotConnectedError("No Bluesky channel found in Buffer. Connect your Bluesky profile first.")

    def get_threads_channel_id(self) -> Optional[str]:
        """Find the Threads channel ID."""
        channels = self.get_channels()
        for ch in channels:
            if ch.get("service") == "threads":
                logger.info(f"Found Threads channel: {ch['name']} (id: {ch['id']})")
                return ch["id"]
        raise BufferChannelNotConnectedError("No Threads channel found in Buffer. Connect your Threads profile first.")

    def get_youtube_channel_id(self) -> Optional[str]:
        """Find the YouTube channel ID."""
        channels = self.get_channels()
        for ch in channels:
            if ch.get("service") == "youtube":
                logger.info(f"Found YouTube channel: {ch['name']} (id: {ch['id']})")
                return ch["id"]
        raise BufferChannelNotConnectedError("No YouTube channel found in Buffer. Connect your YouTube channel first.")

    def get_facebook_channel_id(self) -> Optional[str]:
        """Find the Facebook channel ID."""
        channels = self.get_channels()
        for ch in channels:
            if ch.get("service") == "facebook":
                logger.info(f"Found Facebook channel: {ch['name']} (id: {ch['id']})")
                return ch["id"]
        raise BufferChannelNotConnectedError("No Facebook channel found in Buffer. Connect your Facebook page first.")

    def create_post(
        self,
        channel_id: str,
        text: str,
        scheduled_at: Optional[str] = None,
        channel: str = "linkedin",
    ) -> dict:
        """
        Create a post in Buffer.
        scheduled_at: ISO 8601 datetime string e.g. '2026-03-18T16:00:00Z'
                      If None, adds to next available queue slot.
        channel: 'linkedin' | 'x' | 'bluesky' | 'threads' | 'youtube' | 'facebook' — Facebook
                 requires an explicit metadata.facebook.type of 'post', 'story', or 'reel'.
        """
        mutation = """
        mutation CreatePost($input: CreatePostInput!) {
          createPost(input: $input) {
            ... on PostActionSuccess {
              post {
                id
                text
                status
              }
            }
            ... on MutationError {
              message
            }
          }
        }
        """
        # Schedule uses create_post (not create_scheduled_post), so apply the
        # same platform limits here before sending content to Buffer. This is
        # especially important for generated X posts, which can exceed the
        # prompt's requested limit after generation and cleanup.
        text = self._apply_channel_text_limit(text, channel)
        post_input: dict[str, Any] = {
            "channelId": channel_id,
            "text": text,
            "schedulingType": "automatic",
            "mode": "addToQueue",
        }
        if channel == "facebook":
            post_input["metadata"] = {"facebook": {"type": "post"}}
        # If scheduled_at is provided, Buffer API may require a different schedulingType or field. Adjust as needed.
        # If you want to support scheduled time, you may need to use a different mutation or input structure.
        data = self._query(mutation, {"input": post_input})
        result = data.get("createPost", {})
        if "message" in result:
            msg = result["message"]
            if "limit reached" in msg.lower() or "scheduled posts limit" in msg.lower():
                raise BufferQueueFullError(msg)
            raise RuntimeError(f"Buffer createPost error: {msg}")
        post = result.get("post", {})
        logger.info(f"Post created: id={post.get('id')} status={post.get('status')}")
        return post

    def create_scheduled_post(
        self,
        channel_id: str,
        text: str,
        first_comment: Optional[str] = None,
        channel: str = "linkedin",
    ) -> dict:
        """
        Schedule a post to the next available Buffer queue slot.
        channel: 'linkedin' | 'x' | 'bluesky' — used to apply per-platform char limits.
        first_comment: LinkedIn first comment text (placed in metadata.linkedin.firstComment).
        """
        mutation = """
        mutation CreateScheduledPost($input: CreatePostInput!) {
          createPost(input: $input) {
            ... on PostActionSuccess {
              post {
                id
                text
                status
              }
            }
            ... on MutationError {
              message
            }
          }
        }
        """
        text = self._apply_channel_text_limit(text, channel)

        post_input: dict = {
            "channelId": channel_id,
            "text": text,
            "schedulingType": "automatic",
            "mode": "addToQueue",
        }
        if first_comment:
            post_input["metadata"] = {"linkedin": {"firstComment": first_comment}}
        elif channel == "facebook":
            post_input["metadata"] = {"facebook": {"type": "post"}}

        data = self._query(mutation, {"input": post_input})
        result = data.get("createPost", {})
        if "message" in result:
            msg = result["message"]
            if "limit reached" in msg.lower() or "scheduled posts limit" in msg.lower():
                raise BufferQueueFullError(msg)
            raise RuntimeError(f"Buffer createPost error: {msg}")
        post = result.get("post", {})
        logger.info(f"Scheduled post: id={post.get('id')} status={post.get('status')}")
        return post

    @staticmethod
    def _apply_channel_text_limit(text: str, channel: str) -> str:
        """Fit text to supported platform limits while preserving complete X URLs."""
        channel = (channel or "").lower()
        # Leave the standard 23-character X URL allowance unused for scheduled
        # standalone posts. Buffer's validation has rejected bodies at exactly
        # 280 effective characters, so keep the final outbound body at the
        # same 257-character budget used by our X generators and curator.
        limits = {
            "x": X_CHAR_LIMIT - X_URL_CHARS,
            "twitter": X_CHAR_LIMIT - X_URL_CHARS,
            "bluesky": 300,
        }
        limit = limits.get(channel)
        if limit is None:
            return text

        if channel in {"x", "twitter"}:
            original_effective_len = BufferService._x_effective_length(text)
            if original_effective_len > limit:
                fitted = BufferService._truncate_x_preserving_urls(text, limit=limit)
                logger.warning(
                    "X post truncated using URL-aware logic: effective_len=%d -> %d.",
                    original_effective_len,
                    BufferService._x_effective_length(fitted),
                )
                return fitted
            return text

        if len(text) > limit:
            logger.warning("Post truncated to %d chars for channel '%s'.", limit, channel)
            return text[: limit - 1] + "…"
        return text

    @staticmethod
    def _x_effective_length(text: str, url_chars: int = 23) -> int:
        """Return X/Twitter effective character length with fixed URL counting."""
        url_matches = list(_URL_RE.finditer(text))
        if not url_matches:
            return len(text)

        raw_url_chars = sum(m.end() - m.start() for m in url_matches)
        return len(text) - raw_url_chars + (len(url_matches) * url_chars)

    @staticmethod
    def _truncate_x_preserving_urls(text: str, limit: int = 280, url_chars: int = 23) -> str:
        """Trim non-URL content to fit X limits while preserving complete URLs."""
        matches = list(_URL_RE.finditer(text))
        if not matches:
            return text[: limit - 1] + "…" if len(text) > limit else text

        token_count = len(matches)
        non_url_budget = limit - (token_count * url_chars)

        # Degenerate case: too many URLs to fit. Keep as many complete URLs as possible.
        if non_url_budget < 0:
            kept: list[str] = []
            remaining = limit
            for match in matches:
                if remaining >= url_chars:
                    kept.append(match.group(0))
                    remaining -= url_chars
                else:
                    break
            return " ".join(kept)

        out: list[str] = []
        cursor = 0
        remaining_non_url = non_url_budget
        truncated = False

        for match in matches:
            segment = text[cursor:match.start()]
            if segment:
                if remaining_non_url >= len(segment):
                    out.append(segment)
                    remaining_non_url -= len(segment)
                elif remaining_non_url > 0:
                    clipped = segment[: max(0, remaining_non_url - 1)].rstrip()
                    out.append((clipped + "…") if clipped else "…")
                    remaining_non_url = 0
                    truncated = True
                else:
                    truncated = True

            out.append(match.group(0))
            cursor = match.end()

        tail = text[cursor:]
        if tail:
            if remaining_non_url >= len(tail):
                out.append(tail)
            elif remaining_non_url > 0:
                clipped = tail[: max(0, remaining_non_url - 1)].rstrip()
                out.append((clipped + "…") if clipped else "…")
                truncated = True
            else:
                truncated = True

        result = "".join(out)
        if truncated:
            result = re.sub(r"[ \t]{2,}", " ", result)
            result = re.sub(r"\n{3,}", "\n\n", result).strip()
        return result

    def create_idea(self, text: str, title: str = "") -> dict:
        """
        Create a draft idea in Buffer (for review before scheduling).
        Ideas show up in Buffer's Ideas board for manual review.
        """
        org_id = self.get_organization_id()
        mutation = """
        mutation CreateIdea($input: CreateIdeaInput!) {
          createIdea(input: $input) {
            ... on Idea {
              id
              content {
                title
                text
              }
            }
          }
        }
        """
        content: dict = {"text": text}
        if title:
            content["title"] = title
        variables = {
            "input": {
                "organizationId": org_id,
                "content": content,
            }
        }
        data = self._query(mutation, variables)
        idea = data.get("createIdea", {})
        logger.info(f"Idea created: id={idea.get('id')}")
        return idea

    def get_scheduled_posts(self, channel_id: str, limit: int = 50) -> list:
        """
        Get all pending scheduled posts for a channel (status: scheduled).

        WARNING: Posts scheduled beyond the acceptance window, or posts that are deleted from Buffer before they are published, will be considered 'not accepted' if you run the reconcile process before they are published. If you delete a scheduled post or run reconcile before Buffer marks the post as 'sent', it will be treated as missed or rejected. Only run reconcile after all intended posts have been published to avoid losing track of scheduled content.
        """
        query = """
        query GetScheduledPosts($input: PostsInput!, $first: Int) {
          posts(input: $input, first: $first) {
            edges {
              node {
                id
                text
                dueAt
                status
              }
            }
            pageInfo {
              hasNextPage
              endCursor
            }
          }
        }
        """
        org_id = self.get_organization_id()
        variables = {
            "input": {
                "organizationId": org_id,
                "sort": [
                    {"field": "dueAt", "direction": "asc"},
                    {"field": "createdAt", "direction": "desc"}
                ],
                "filter": {
                    "status": ["scheduled"],
                    "channelIds": [channel_id],
                },
            },
            "first": limit,
        }
        data = self._query(query, variables)
        edges = data.get("posts", {}).get("edges", [])
        return [e["node"] for e in edges if e.get("node")]

    def get_published_posts(self, channel_id: str, limit: int = 50) -> list[dict]:
        """Fetch confirmed-published (sent) posts for *channel_id*.

        Uses the top-level ``posts`` query with a sent status filter and
        forward pagination via Relay ``first`` / ``after`` cursors.
        Returns a list of dicts with keys: id, text, status, dueAt.
        """
        query = """
        query GetPublishedPosts($input: PostsInput!, $first: Int) {
          posts(input: $input, first: $first) {
            edges {
              node {
                id
                text
                status
                dueAt
              }
            }
            pageInfo {
              hasNextPage
              endCursor
            }
          }
        }
        """
        org_id = self.get_organization_id()
        variables = {
            "input": {
                "organizationId": org_id,
                "filter": {
                    "channelIds": [channel_id],
                    "status": ["sent"],
                },
            },
            "first": limit,
        }
        data = self._query(query, variables)
        edges = data.get("posts", {}).get("edges", [])
        return [e["node"] for e in edges if e.get("node")]
