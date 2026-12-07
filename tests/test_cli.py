from unittest.mock import patch

from typer.testing import CliRunner

from pubflow.cli import app


runner = CliRunner()


def test_root_help_uses_subject_action_groups():
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    for subject in (
        "campaign",
        "dataset",
        "publication",
        "archive",
        "stac",
        "grist",
        "report",
    ):
        assert subject in result.stdout

    assert "run-diagnostics" not in result.stdout
    assert "cleanup-stac-items" not in result.stdout


def test_publication_help_lists_actions():
    result = runner.invoke(app, ["publication", "--help"])

    assert result.exit_code == 0
    assert "run" in result.stdout
    assert "retry" in result.stdout
    assert "diagnose" in result.stdout
    assert "profile" in result.stdout


def test_publication_profile_shows_active():
    with patch(
        "pubflow.cli.get_active_esg_profile",
        return_value="EAST-int",
    ):
        result = runner.invoke(app, ["publication", "profile"])

    assert result.exit_code == 0, result.output
    assert result.stdout.strip() == "EAST-int"


def test_publication_profile_set_switches_profile():
    with patch(
        "pubflow.cli.set_active_esg_profile",
        return_value="EAST-prod",
    ) as set_profile:
        result = runner.invoke(
            app,
            ["publication", "profile", "set", "EAST-prod"],
        )

    assert result.exit_code == 0, result.output
    set_profile.assert_called_once_with("EAST-prod")
    assert "EAST-prod" in result.stdout


def test_publication_profile_set_rejects_unknown_profile():
    with patch(
        "pubflow.cli.set_active_esg_profile",
        side_effect=ValueError("Unknown ESG config profile 'EAST'. "
            "Available profiles: EAST-int, WEST-int"),
    ):
        result = runner.invoke(
            app,
            ["publication", "profile", "set", "EAST"],
        )

    assert result.exit_code == 1
    assert "Unknown ESG config profile" in result.output


def test_stac_help_lists_reconciliation():
    result = runner.invoke(app, ["stac", "--help"])

    assert result.exit_code == 0
    assert "reconcile" in result.stdout


def test_stac_reconcile_requires_campaign_or_all_campaigns():
    result = runner.invoke(app, ["stac", "reconcile"])

    assert result.exit_code == 1
    assert "exactly one campaign" in result.output


def test_stac_reconcile_accepts_all_campaigns():
    reconciliation = {
        "run_id": "run",
        "selected": 0,
        "counts": {},
        "comparisons": {},
        "classifications": {},
        "results": [],
    }
    with patch(
        "pubflow.cli.reconcile_campaign",
        return_value=reconciliation,
    ) as reconcile:
        result = runner.invoke(app, ["stac", "reconcile", "--all-campaigns"])

    assert result.exit_code == 0, result.output
    assert reconcile.call_args.args[0] is None


def test_version_is_0_2_0():
    result = runner.invoke(app, ["version"])

    assert result.exit_code == 0
    assert result.stdout.strip() == "pubflow 0.2.0"


def test_legacy_command_remains_available():
    result = runner.invoke(app, ["publish", "--help"])

    assert result.exit_code == 0
    assert "--batch-size" in result.stdout


def test_publication_run_forwards_timeout_and_retry_options():
    with patch("pubflow.cli.publish_campaign") as publish:
        result = runner.invoke(
            app,
            [
                "publication", "run", "campaign",
                "--timeout-seconds", "42",
                "--no-status-retries", "3",
            ],
        )

    assert result.exit_code == 0, result.output
    publish.assert_called_once_with(
        "campaign",
        limit=None,
        batch_size=50,
        timeout_seconds=42,
        no_status_retries=3,
    )


def test_publication_dry_run_does_not_pass_execution_only_options():
    with patch("pubflow.cli.dry_run_campaign") as dry_run:
        result = runner.invoke(
            app,
            [
                "publication", "run", "campaign", "--dry-run",
                "--timeout-seconds", "42",
                "--no-status-retries", "3",
            ],
        )

    assert result.exit_code == 0, result.output
    dry_run.assert_called_once_with("campaign", limit=None, batch_size=50)
