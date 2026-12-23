# Read by gunicorn by itself. Without threads one slow page (or a slow Slack message) makes every other visitor wait.
threads = 4
