"""Chat module: interface and /chat endpoint logic.

This module contains all chat-related system functionality:
- HTML templates for the chat interface in templates/chat.html
- /chat endpoint logic in web.py
- ChatError exception management
"""

from reqs_asistant.errors import ChatError

__all__ = ["ChatError"]