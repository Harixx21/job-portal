from functools import wraps
from hashlib import sha256

from django.core.cache import cache
from django.http import HttpResponse


def rate_limit(scope, limit, window, identity=None, identity_limit=None, methods=('POST',)):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method not in methods:
                return view(request, *args, **kwargs)

            client_ip = request.META.get('REMOTE_ADDR', 'unknown')
            checks = [(f'{scope}:ip:{client_ip}', limit)]
            if identity:
                value = identity(request, args, kwargs)
                if value:
                    checks.append((f'{scope}:identity:{value}', identity_limit or limit))

            try:
                for value, maximum in checks:
                    digest = sha256(value.casefold().encode('utf-8')).hexdigest()
                    key = f'rate-limit:{scope}:{digest}'
                    if cache.add(key, 1, timeout=window):
                        continue
                    try:
                        count = cache.incr(key)
                    except ValueError:
                        if cache.add(key, 1, timeout=window):
                            continue
                        count = cache.incr(key)
                    if count > maximum:
                        return HttpResponse('Too many requests. Please try again later.', status=429)
            except Exception:
                return HttpResponse('Request protection is temporarily unavailable.', status=503)

            return view(request, *args, **kwargs)

        return wrapped

    return decorator