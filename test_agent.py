import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from email.utils import format_datetime
from bs4 import BeautifulSoup
import agent


class AgentTests(unittest.TestCase):
    def test_follow_up(self):
        pages = {
            "https://example.com/": '<a href="/contact">Contact</a>',
            "https://example.com/contact": '<a href="mailto:office@example.com">Write</a>'
        }
        def fake(url):
            return url, BeautifulSoup(pages[url], "html.parser")
        source = agent.fact("https://example.com/", "https://example.com/")
        with patch.object(agent, "wiki", return_value=("Example", {"site": source}, [])), \
             patch.object(agent, "headlines", return_value=[]), \
             patch.object(agent, "public_page", side_effect=fake):
            report = agent.research("Example")
        self.assertEqual(report["facts"]["contact"]["url"], "https://example.com/contact")
        self.assertNotIn("people", report["facts"])
        self.assertEqual(len(report["questions"]), 3)

    def test_news_filter(self):
        date = format_datetime(datetime.now(timezone.utc))
        item = '<item><title>Acme announces expansion</title><pubDate>'+date+'</pubDate><link>https://example.com/a</link></item>'
        with patch.object(agent, "get", return_value="<rss>"+item*2+item.replace("Acme","Other")+"</rss>"):
            self.assertEqual(len(agent.headlines("Acme")), 1)

    def test_private_addresses(self):
        for ip in ["127.0.0.1", "169.254.169.254", "10.0.0.1"]:
            with self.assertRaises(ValueError):
                agent.public_page("https://"+ip)

    def test_blank(self):
        with self.assertRaises(ValueError):
            agent.research(" ")

if __name__ == "__main__":
    unittest.main()
