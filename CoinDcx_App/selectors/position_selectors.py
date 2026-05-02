from ..models import Position

def get_user_open_positions(user):
    return Position.objects.filter(user=user, status="open")
