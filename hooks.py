def post_init_hook(env):
    """Give every company that has a sales journal its journal for statements of services."""
    for company in env["res.company"].search([]):
        env["account.journal"]._create_customer_self_billing_journal(company)
