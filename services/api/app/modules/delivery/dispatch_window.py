"""Optional dispatch duration constraint; estimated route time, not a delivery promise."""


def window_fields(max_minutes):
    if max_minutes is None:
        return {}, {}
    if type(max_minutes) is not int or not 1 <= max_minutes <= 1440:
        raise ValueError('Route duration limit must be an integer from 1 to 1440 minutes')
    return {'latest_min': 0}, {'latest_min': max_minutes}


def meets_limit(route, max_minutes):
    window_fields(max_minutes)
    if route.get('status') != 'feasible':
        return False
    if max_minutes is None:
        return True
    duration = route.get('estimated_travel_and_wait_minutes')
    stops = route.get('stops')
    if type(duration) is not int or not 0 <= duration <= max_minutes or not stops:
        return False
    if stops[0].get('arrival_min') != 0 or stops[-1].get('arrival_min') != duration:
        return False
    return True
