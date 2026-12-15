{
    "name": "e-JRfacture Website",
    "summary": "Public catalog, website and customer portal",
    "version": "20.0.1.2.0",
    "category": "Website",
    "license": "LGPL-3",
    "author": "e-JRfacture",
    "depends": ["website", "website_sale", "portal", "ejrf_commerce"],
    "data": [
        "views/ejrf_website_templates.xml",
        "views/branding_templates.xml",
        "data/access_defaults.xml",
    ],
    "demo": [],
    "assets": {
        "web.assets_frontend": [
            "ejrf_website/static/src/scss/ejrf_public.scss",
            "ejrf_website/static/src/scss/branding.scss",
            "ejrf_website/static/src/js/submit.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}

