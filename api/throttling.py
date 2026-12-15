from redis.exceptions import RedisError
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.throttling import AnonRateThrottle as DjangoAnonRateThrottle
from rest_framework.throttling import ScopedRateThrottle as DjangoScopedRateThrottle
from rest_framework.throttling import UserRateThrottle as DjangoUserRateThrottle


class RateLimitStoreUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = 'Request protection is temporarily unavailable.'
    default_code = 'rate_limit_store_unavailable'


class FailClosedThrottleMixin:
    def allow_request(self, request, view):
        try:
            return super().allow_request(request, view)
        except (RedisError, OSError):
            raise RateLimitStoreUnavailable from None


class AnonRateThrottle(FailClosedThrottleMixin, DjangoAnonRateThrottle):
    pass


class UserRateThrottle(FailClosedThrottleMixin, DjangoUserRateThrottle):
    pass


class ScopedRateThrottle(FailClosedThrottleMixin, DjangoScopedRateThrottle):
    pass
