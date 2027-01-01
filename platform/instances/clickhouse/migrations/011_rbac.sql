CREATE DATABASE IF NOT EXISTS rbac;

CREATE TABLE IF NOT EXISTS rbac.users
(
    sub String,
    id String,
    status String
)
ENGINE = MergeTree
ORDER BY sub;

CREATE TABLE IF NOT EXISTS rbac.groups
(
    id String,
    name String
)
ENGINE = MergeTree
ORDER BY id;

CREATE TABLE IF NOT EXISTS rbac.roles
(
    id String,
    actions Array(String)
)
ENGINE = MergeTree
ORDER BY id;

CREATE TABLE IF NOT EXISTS rbac.group_grants
(
    group_id String,
    label String
)
ENGINE = MergeTree
ORDER BY (group_id, label);

CREATE TABLE IF NOT EXISTS rbac.group_denies
(
    group_id String,
    label String
)
ENGINE = MergeTree
ORDER BY (group_id, label);

CREATE TABLE IF NOT EXISTS rbac.user_groups
(
    sub String,
    group_id String
)
ENGINE = MergeTree
ORDER BY (sub, group_id);

CREATE TABLE IF NOT EXISTS rbac.user_roles
(
    sub String,
    role_id String
)
ENGINE = MergeTree
ORDER BY (sub, role_id);

CREATE TABLE IF NOT EXISTS rbac.user_grants
(
    sub String,
    label String
)
ENGINE = MergeTree
ORDER BY (sub, label);

CREATE TABLE IF NOT EXISTS rbac.user_denies
(
    sub String,
    label String
)
ENGINE = MergeTree
ORDER BY (sub, label);
