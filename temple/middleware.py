from urllib.parse import urlsplit


class ProxySchemeMiddleware:
    """Behind the Next.js proxy (DJANGO_BEHIND_PROXY=1) the site may be served over https while the
    proxy reports http, when nginx does not pass X-Forwarded-Proto. If the browser's Origin is the
    same host as the forwarded host, take its scheme, so the CSRF origin check matches the site."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin, host = request.META.get('HTTP_ORIGIN'), request.META.get('HTTP_X_FORWARDED_HOST')
        if origin and host:
            parts = urlsplit(origin)
            if parts.scheme in ('http', 'https') and parts.netloc == host.split(',')[0].strip():
                request.META['HTTP_X_FORWARDED_PROTO'] = parts.scheme
        return self.get_response(request)
