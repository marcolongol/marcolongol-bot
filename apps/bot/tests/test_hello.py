"""Hello unit test module."""

from marcolongol_bot.hello import hello


def test_hello():
    """Test the hello function."""
    assert hello() == "Hello bot"
