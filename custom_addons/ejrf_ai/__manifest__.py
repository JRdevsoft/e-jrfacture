{
    "name": "e-JRfacture AI Assistant",
    "summary": "Permission-aware natural language assistant",
    "version": "20.0.1.0.0",
    "category": "Services",
    "license": "LGPL-3",
    "author": "e-JRfacture",
    "depends": ["ejrf_ui", "ejrf_ecf"],
    "data": ["views/res_company_views.xml"],
    "assets": {
        "web.assets_backend": [
            "ejrf_ai/static/src/**/*",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
