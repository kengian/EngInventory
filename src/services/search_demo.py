# Demo tools for the video (guideline 5). OFF by default.
#
#   ENGINVENTORY_LOG_SEARCH=1    write the time of every search to app.log
#   ENGINVENTORY_SLOW_SEARCH=1   use a plain linear scan instead of the AVL tree
#                                (deliberately slow, O(n)) and log it too
#
# Complexity: the fast search is O(log n + m); the slow one is O(n).

import logging
import os
import time
from typing import Any, Dict, List, Optional

from src.dsa.merge_sort import merge_sort
from src.services.item_service import ItemService

logger = logging.getLogger("enginventory")


def _slow_find(items: ItemService, text: str, category: Optional[str],
               sort_by: str) -> List[Dict[str, Any]]:
    """The slow way: look at EVERY item, one by one. O(n)"""
    query = text.strip().lower()
    results = []
    for item in items.list_items_by_name():
        matches = (query == ""
                   or item["name"].lower().startswith(query)
                   or (query.isdigit() and str(item["item_id"]) == query))
        if matches and items._matches_category(item, category):
            results.append(item)

    if sort_by == "category":
        results = merge_sort(results, key=lambda item: (item["category"].lower(),
                                                        item["name"].lower()))
    return results


def install_search_demo_tools(items: ItemService) -> None:
    """Turn on timing in the log and/or the slow search, if the environment
    variables ask for it. Does nothing otherwise. O(1)"""
    slow = os.environ.get("ENGINVENTORY_SLOW_SEARCH") == "1"
    log_it = slow or os.environ.get("ENGINVENTORY_LOG_SEARCH") == "1"
    if not log_it:
        return

    fast_find = items.find

    def timed_find(text: str, category: Optional[str] = None,
                   sort_by: str = "name") -> List[Dict[str, Any]]:
        start = time.perf_counter()
        if slow:
            results = _slow_find(items, text, category, sort_by)
        else:
            results = fast_find(text, category, sort_by)
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info("SEARCH mode=%s items=%s query=%r results=%s ms=%.3f",
                    "slow-linear" if slow else "fast-avl", items.count(),
                    text, len(results), elapsed_ms)
        return results

    items.find = timed_find
    logger.info("SEARCH_DEMO_TOOLS slow=%s", slow)