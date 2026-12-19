# Bishal OS shell prompt: user@bishal-os, path, git branch, exit-aware.
# Only for interactive bash; safe to delete /etc/profile.d/bishal-prompt.sh.
case "$-" in *i*) ;; *) return 0 2>/dev/null || exit 0 ;; esac
[ -n "${BASH_VERSION:-}" ] || return 0 2>/dev/null || exit 0

__bishal_git_branch() {
    b=$(git symbolic-ref --short -q HEAD 2>/dev/null) || return
    printf ' (%s)' "$b"
}
# navy/blue user, orange path accent, violet git branch (brand palette)
PS1='\[\e[1;34m\]\u@bishal-os\[\e[0m\] \[\e[33m\]\w\[\e[35m\]$(__bishal_git_branch)\[\e[0m\]\n\[\e[1;32m\]❯\[\e[0m\] '
export PS1
