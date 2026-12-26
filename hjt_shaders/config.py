REPO = "GladiusTyrfing/HJT_Shaders"
BRANCH = "main"
USER_AGENT = "HJT-Shaders"
TIMEOUT = 20

DISCORD = "https://discord.gg/J4p9EmasYF"
PACKAGE_DIR = "hjt_shaders"
SHIPPED_PROFILES = ("zzz", "genshin")
RELEASE_ASSET = r"^hjt_shaders-.*\.zip$"

FBX_PLUS_ID = "hjt_fbx_plus"
FBX_PLUS_NAME = "HJT FBX+"
FBX_PLUS_REPO = "Jideeh1/HJT-FBX-PLUS"
FBX_PLUS_ASSET = r"^hjt[_\-]?fbx[_\-]?plus.*\.zip$"


def page(repo=REPO):
    return "https://github.com/%s" % repo


def raw(path, repo=REPO, branch=BRANCH, ref=None):
    from urllib.parse import quote
    return "https://raw.githubusercontent.com/%s/%s/%s" % (repo, ref or branch, quote(path.lstrip("/")))


def releases_api(repo=REPO):
    return "https://api.github.com/repos/%s/releases?per_page=100" % repo


def commits_api(path, repo=REPO, branch=BRANCH):
    return "https://api.github.com/repos/%s/commits?sha=%s&path=%s&per_page=1" % (repo, branch, path)


def tree_api(sha, repo=REPO):
    return "https://api.github.com/repos/%s/git/trees/%s?recursive=1" % (repo, sha)
