{
    "name": "e-JRfacture UI",
    "summary": "Simplified private OWL experience",
    "version": "20.0.1.0.0",
    "category": "Services",
    "license": "LGPL-3",
    "author": "e-JRfacture",
    "depends": ["web", "ejrf_core", "ejrf_commerce"],
    "data": [],
    "demo": [],
    "assets": {},
    "installable": True,
    "application": True,
    "auto_install": False,
    "assets": {
        "web.assets_backend": [
            "ejrf_ui/static/src/**/*",
        ],
    },
    "data": [
        "views/ejrf_ui_views.xml",
    ],
}

