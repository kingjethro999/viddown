"""Shell completions generated from the live argparse parser."""
from __future__ import annotations

def long_options() -> list[str]:
    from .cli import build_parser
    opts = []
    for action in build_parser()._actions:
        opts.extend(o for o in action.option_strings if o.startswith("--"))
    return sorted(set(opts))

def bash_completion() -> str:
    words = " ".join(long_options())
    return ("_viddown() {\n"
            "  local cur=\"${COMP_WORDS[COMP_CWORD]}\"\n"
            f"  COMPREPLY=( $(compgen -W \"{words} --help --version\" -- \"$cur\") )\n"
            "}\ncomplete -F _viddown viddown\n")

def zsh_completion() -> str:
    words = " ".join(long_options())
    return ("#compdef viddown\n"
            f"_arguments {words}\n"
            "compdef _viddown viddown\n")

def powershell_completion() -> str:
    words = " ".join(long_options())
    return ("Register-ArgumentCompleter -CommandName viddown -ScriptBlock {\n"
            f"  param($wordToComplete); '{words}'.Split(' ') | Where-Object {{ $_ -like \"$wordToComplete*\" }}\nuses_placeholder\n"
            "}\n")

def completion_for(shell: str) -> str:
    return {"bash": bash_completion(), "zsh": zsh_completion(), "powershell": powershell_completion()}[shell]
