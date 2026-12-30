# Local cluster loop on k3d: `tilt up`. Runs the real image and chart against Webex.
# Needs the k3d-dev cluster (~/.config/k3d/dev-cluster.yaml) with its local registry,
# and .env. Stop other copies of the bot first: each one answers.

if k8s_context() != 'k3d-dev':
    fail("Tilt only deploys to k3d-dev (current context: %s)" % k8s_context())

NAME = 'marcolongol-bot'
CHART = './apps/bot/chart'

# The chart reads its settings from a Secret, here made from .env.
watch_file('.env')
k8s_yaml(local(
    ['kubectl', 'create', 'secret', 'generic', NAME, '--from-env-file=.env', '--dry-run=client', '-o', 'yaml'],
    quiet=True,
    echo_off=True,
))

docker_build(
    'ghcr.io/marcolongol/marcolongol-bot',
    context='.',
    dockerfile='./apps/bot/Dockerfile',
    only=[
        './pyproject.toml',
        './uv.lock',
        './apps/bot/pyproject.toml',
        './apps/bot/README.md',
        './apps/bot/config.py',
        './apps/bot/src',
        './libs/sprint-reports/pyproject.toml',
        './libs/sprint-reports/README.md',
        './libs/sprint-reports/src',
    ],
)

k8s_yaml(helm(CHART, name=NAME, set=['timeZone=' + os.getenv('TZ', '')]))
k8s_resource(NAME, labels=['app'])
