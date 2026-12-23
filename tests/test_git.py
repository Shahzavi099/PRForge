import pytest

from prforge.exceptions import GitError
from prforge.services import git


def test_github_token_is_hidden_in_git_errors(tmp_path):
    # Git repeats the unknown command name in its error message
    with pytest.raises(GitError) as error:
        git._run(["test-github-token"], cwd=tmp_path)
    message = str(error.value)
    assert "***" in message
    assert "test-github-token" not in message
