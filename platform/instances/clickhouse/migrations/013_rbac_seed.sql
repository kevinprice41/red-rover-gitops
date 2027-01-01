-- Review seed matching red-rover-rbac seed.py. Safe to re-run only as a
-- first apply; migrate.sh records the filename after success.
INSERT INTO rbac.roles (id, actions) VALUES
    ('ROL-reader', ['read', 'query']),
    ('ROL-author', ['read', 'query', 'write']),
    ('ROL-runner', ['read', 'query', 'run']),
    ('ROL-operator', ['read', 'query', 'write', 'run', 'admin']);

INSERT INTO rbac.groups (id, name) VALUES
    ('GRP-product-a-discovery', 'Product A discovery'),
    ('GRP-product-a-architecture', 'Product A architecture'),
    ('GRP-foundation-operator', 'Foundation operator'),
    ('GRP-product-a-runner', 'Product A runner');

INSERT INTO rbac.group_grants (group_id, label) VALUES
    ('GRP-product-a-discovery', 'rr:product:product-a:hub:requirements'),
    ('GRP-product-a-discovery', 'rr:product:product-a:hub:evidence'),
    ('GRP-product-a-discovery', 'rr:class:product'),
    ('GRP-product-a-architecture', 'rr:product:product-a:hub:architecture'),
    ('GRP-product-a-architecture', 'rr:class:product'),
    ('GRP-foundation-operator', 'rr:foundation'),
    ('GRP-foundation-operator', 'rr:product:product-a'),
    ('GRP-foundation-operator', 'rr:product:product-b'),
    ('GRP-foundation-operator', 'rr:class:internal'),
    ('GRP-foundation-operator', 'rr:class:product'),
    ('GRP-product-a-runner', 'rr:product:product-a'),
    ('GRP-product-a-runner', 'rr:product:product-a:harness'),
    ('GRP-product-a-runner', 'rr:product:product-a:registry:agents'),
    ('GRP-product-a-runner', 'rr:class:product');
