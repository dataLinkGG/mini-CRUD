def test_health_route_is_registered(app):
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    assert "/api/health" in rules
