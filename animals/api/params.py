"""Query-string helpers shared by the API views."""


def without_empty(query_params):
    """Copy of the query string without options a form left on "Any"."""
    cleaned = query_params.copy()
    for key in list(cleaned.keys()):
        cleaned.setlist(
            key, [value for value in cleaned.getlist(key) if value]
        )
        if not cleaned.getlist(key):
            del cleaned[key]
    return cleaned


def validated(serializer_class, request):
    """Return the validated query parameters, or answer with HTTP 400."""
    params = serializer_class(data=without_empty(request.query_params))
    params.is_valid(raise_exception=True)
    return params.validated_data
