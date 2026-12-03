import json
from datetime import timedelta
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from .models import Survey


def serialize_survey(survey):
    return {
        'id': survey.id,
        'title': survey.title,
        'link': survey.link,
        'sender_name': survey.sender_name,
        'contact': survey.contact,
        'reward': survey.reward,
        'created_at': survey.created_at.isoformat(),
        'expires_at': survey.expires_at.isoformat(),
    }


@csrf_exempt  # Allows POST requests from JS fetch() without CSRF setup for now
def surveys_api(request):
    # Auto-delete surveys older than 7 days
    cutoff = timezone.now() - timedelta(days=7)
    Survey.objects.filter(created_at__lt=cutoff).delete()

    if request.method == 'GET':
        surveys = Survey.objects.order_by('-created_at')
        return JsonResponse({'surveys': [serialize_survey(s) for s in surveys]})

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        required = ['title', 'link', 'sender_name', 'contact']
        missing = [field for field in required if not str(data.get(field, '')).strip()]
        if missing:
            return JsonResponse({'error': f'Missing fields: {", ".join(missing)}'}, status=400)

        survey = Survey.objects.create(
            title=data['title'].strip(),
            link=data['link'].strip(),
            sender_name=data['sender_name'].strip(),
            contract=data['contact'].strip(),
            reward=str(data.get('reward', '')).strip(),
        )
        return JsonResponse(serialize_survey(survey), status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)