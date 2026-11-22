from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        detail = response.data
        if isinstance(detail, dict) and 'detail' in detail:
            response.data = {'error': detail['detail'], 'code': getattr(detail['detail'], 'code', 'error')}
        else:
            response.data = {'errors': detail}
    return response
