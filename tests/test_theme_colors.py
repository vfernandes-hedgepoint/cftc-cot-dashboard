"""Dark-theme fix: the current-year line used a fixed black and vanished on the dark background.

Reproduces the old bug: on the dark theme, open_interest.get_year_color_map gave the current year "black".
"""

import unittest
from unittest.mock import patch

from pages_app import open_interest, theme_colors


class CurrentYearLineColorTest(unittest.TestCase):
    def test_dark_theme_gets_light_text_color(self):
        with patch.object(theme_colors, "theme_type", return_value="dark"):
            self.assertEqual(theme_colors.current_year_line_color(), "#fafafa")

    def test_light_theme_gets_dark_text_color(self):
        with patch.object(theme_colors, "theme_type", return_value="light"):
            self.assertEqual(theme_colors.current_year_line_color(), "#31333f")

    def test_open_interest_current_year_is_not_black_on_dark_theme(self):
        with patch.object(theme_colors, "theme_type", return_value="dark"):
            color_map = open_interest.get_year_color_map([2024, 2025, 2026])
        self.assertNotIn(color_map["2026"].lower(), {"black", "#000000", "#111111"})
        self.assertEqual(color_map["2026"], "#fafafa")


if __name__ == "__main__":
    unittest.main()
