import csv

from workflow.database import connect
from workflow.grist import add_records_batched, get_records, update_records_batched

GRIST_BATCH_SIZE = 500


def get_campaign_status_rows():
    conn = connect()
    rows = conn.execute(
        """
        WITH latest_attempt AS (SELECT dataset_id,
                                       status AS    last_attempt_status,
                                       finished_at,
                                       log_file,
                                       ROW_NUMBER() OVER (
                    PARTITION BY dataset_id
                    ORDER BY finished_at DESC NULLS LAST,
                             started_at DESC NULLS LAST,
                             attempt_id DESC NULLS LAST
                ) AS rn
                                FROM publication_attempts)

        SELECT d.dataset_id,
               d.campaign,
               CASE
                   WHEN d.registration_status = 'RETIRED' THEN 'RETIRED'
                   ELSE d.publication_status
               END AS publication_status,
               a.last_attempt_status,
               a.finished_at,
               a.log_file

        FROM datasets d

                 LEFT JOIN latest_attempt a
                           ON d.dataset_id = a.dataset_id
                               AND a.rn = 1

        ORDER BY d.campaign, d.dataset_id
        """
    ).fetchall()
    conn.close()
    return rows


def export_campaign_status(filename):
    rows = get_campaign_status_rows()
    with open(
            filename,
            "w",
            newline="",
    ) as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "dataset_id",
                "campaign",
                "publication_status",
                "last_attempt_status",
                "finished_at",
                "log_file",
            ]
        )
        writer.writerows(rows)


def sync_campaigns_to_grist(
        rows,
):
    table_id = "Campaigns"

    existing = get_records(
        table_id
    )

    existing_by_campaign = {}

    for record in existing.get(
            "records",
            [],
    ):
        fields = record.get(
            "fields",
            {},
        )

        campaign = fields.get(
            "campaign"
        )

        if campaign:
            existing_by_campaign[
                campaign
            ] = record["id"]

    creates = []
    updates = []

    for row in rows:
        fields = {
            "campaign": row["campaign"],
            "project": row["project"],
            "activity": row["activity"],
            "institution": row["institution"],
            "total": row["total"],
            "published": row["published"],
            "failed": row["failed"],
            "pending": row["pending"],
        }

        record_id = existing_by_campaign.get(
            row["campaign"]
        )

        if record_id is None:
            creates.append(
                {
                    "fields": fields,
                }
            )
        else:
            updates.append(
                {
                    "id": record_id,
                    "fields": fields,
                }
            )

    if creates:
        add_records_batched(
            table_id,
            creates,
            batch_size=GRIST_BATCH_SIZE
        )

    if updates:
        update_records_batched(
            table_id,
            updates,
            batch_size=GRIST_BATCH_SIZE
        )


def get_campaign_records():
    conn = connect()
    rows = conn.execute(
        """
        SELECT d.campaign,
               c.project,
               c.activity,
               c.institution,
               COUNT(*) AS total,
               SUM(
                       CASE
                           WHEN d.publication_status = 'SUCCESS'
                               THEN 1
                           ELSE 0
                           END
               )        AS published,
               SUM(
                       CASE
                           WHEN d.publication_status = 'FAILED'
                               THEN 1
                           ELSE 0
                           END
               )        AS failed,
               SUM(
                       CASE
                           WHEN d.publication_status = 'PENDING'
                               THEN 1
                           ELSE 0
                           END
               )        AS pending
        FROM datasets d
                 JOIN campaigns c
                      ON d.campaign = c.name
        WHERE d.registration_status = 'ACTIVE'
        GROUP BY d.campaign,
                 c.project,
                 c.activity,
                 c.institution
        ORDER BY d.campaign
        """
    ).fetchall()
    conn.close()
    return [
        {
            "campaign": row[0],
            "project": row[1],
            "activity": row[2],
            "institution": row[3],
            "total": row[4],
            "published": row[5],
            "failed": row[6],
            "pending": row[7],
        }
        for row in rows
    ]


def sync_to_grist():
    campaign_rows = get_campaign_records()

    sync_campaigns_to_grist(campaign_rows)

    return {
        "campaigns": len(campaign_rows),
    }
