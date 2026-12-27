"""Explicit session context; never share context across users."""
from copy import deepcopy

class Conversation:
    def __init__(self, previous=None):
        self.previous = deepcopy(previous)
    def remember(self, question, query):
        if query.get('action') not in ('clarify','unsupported','knowledge'):
            self.previous={'question':question[:4000], 'query':deepcopy(query)}
    def reset(self):
        self.previous=None
