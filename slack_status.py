"""An emoji on an order's message in Slack moves the order in the admin.

Slack calls /slack/events when somebody adds or takes away an emoji. We then ask Slack for all the
emojis on that message, so it does not matter if calls come twice, late or in the wrong order.
"""
import os
import re
import sys
from datetime import datetime, timedelta

from flask import jsonify, request

EMOJIS = {'x': 'cancelled', 'negative_squared_cross_mark': 'cancelled', '100': 'delivered',
          'white_check_mark': 'confirmed', 'heavy_check_mark': 'confirmed', 'ballot_box_with_check': 'confirmed'}
STRONGEST = ('cancelled', 'delivered', 'confirmed')  # with a tick and a cross on one order, the cross counts


def new_status(now, emojis, added, emoji):
    """Where the order goes, or None to leave it alone."""
    says = {EMOJIS[e] for e in emojis if e in EMOJIS}
    wanted = next((s for s in STRONGEST if s in says), 'pending')
    if added:
        if wanted == 'confirmed' and now != 'pending':
            return None  # a late tick never reopens a finished order
    elif now != EMOJIS[emoji]:
        return None      # somebody has moved it in the admin since
    return wanted if wanted != now else None


def setup(app, db, Order, client, channel):
    @app.route('/slack/events', methods=['POST'])
    def slack_events():
        secret = os.environ.get('SLACK_SIGNING_SECRET', '')
        if not secret:
            return 'Not set up', 503
        from slack_sdk.signature import SignatureVerifier
        try:
            real = SignatureVerifier(secret).is_valid_request(request.get_data(), dict(request.headers))
        except ValueError:
            real = False
        if not real:
            return 'Not from Slack', 403
        call = request.get_json(silent=True) or {}
        if call.get('type') == 'url_verification':
            return jsonify(challenge=call.get('challenge', ''))
        event = call.get('event') or {}
        item, emoji = event.get('item') or {}, event.get('reaction')
        if event.get('type') not in ('reaction_added', 'reaction_removed') or emoji not in EMOJIS or item.get('channel') != channel:
            return ''
        try:
            message = client().reactions_get(channel=channel, timestamp=item['ts'], full=True).get('message') or {}
        except Exception as e:
            print(f'Slack emoji error: {e}', file=sys.stderr)
            return 'Try again', 500  # Slack sends it again by itself
        # Only our own order messages count, not something a person or another app wrote.
        ours = {a.get('user_id') for a in call.get('authorizations') or []}
        number = re.match(r'#(\d{1,9})\b', message.get('text') or '')
        if not number or not message.get('bot_id') or message.get('user') not in ours:
            return ''
        order = Order.query.filter_by(id=int(number[1])).with_for_update().first()
        sent = datetime(1970, 1, 1) + timedelta(seconds=float(item['ts']))
        if not order or abs(sent - order.created_at) > timedelta(days=1):
            return ''
        status = new_status(order.status, [r['name'] for r in message.get('reactions') or []], event['type'] == 'reaction_added', emoji)
        if status:
            print(f'Slack: order #{order.id} {order.status} -> {status}', file=sys.stderr)
            order.status = status
        db.session.commit()
        return ''
