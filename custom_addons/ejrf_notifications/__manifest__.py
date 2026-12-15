{
    "name": "e-JRfacture Notifications",
    "summary": "Resilient notification outbox and HTTPS n8n transport",
    "version": "20.0.1.0.0",
    "license": "LGPL-3",
    "author": "e-JRfacture",
    "depends": ["base", "auth_signup", "ejrf_commerce", "ejrf_saas"],
    "data": [
        "security/security.xml",
        "security/ir.access.csv",
        "data/access.xml",
        "views/outbox.xml",
    ],
    "installable": True,
    "application": False,
}
