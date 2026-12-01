# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tools import sql


def migrate(cr, version):
    if not version or not sql.column_exists(
        cr, "boardkit_dashboard_filter", "model_id"
    ):
        return
    cr.execute(
        """
        INSERT INTO boardkit_dashboard_filter_domain (
            filter_id, model_id, domain, create_uid, create_date, write_uid, write_date
        )
        SELECT id, model_id, domain, create_uid, create_date, write_uid, write_date
          FROM boardkit_dashboard_filter
         WHERE model_id IS NOT NULL
        ON CONFLICT (filter_id, model_id) DO NOTHING
        """
    )
    cr.execute(
        """
        ALTER TABLE boardkit_dashboard_filter
        DROP COLUMN model_id,
        DROP COLUMN domain
        """
    )
