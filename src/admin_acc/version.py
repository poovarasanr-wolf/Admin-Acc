"""Single source of truth for Admin-Acc application metadata."""

APP_NAME = "Admin-Acc"
APP_SLUG = "Admin-Acc"
APP_VERSION = "1.0.0"
APP_VERSION_TUPLE = (1, 0, 0)
APP_RELEASE = "Phase 2"

APP_DESCRIPTION = "Lab management and classroom control console"
APP_AUTHOR = "POOVARASAN R - SMARTS LAB (VIT Chennai)"
APP_COMPANY = "Admin-Acc"
APP_PUBLISHER = "POOVARASAN R - SMARTS LAB (VIT Chennai)"
APP_COPYRIGHT = "Copyright (c) 2026 POOVARASAN R - SMARTS LAB (VIT Chennai)"
APP_BUILT_BY = "POOVARASAN R - SMARTS LAB (VIT Chennai)"
APP_FOOTER = "Build by - POOVARASAN R | SMARTS LAB (VIT Chennai)"
APP_LICENSE = "MIT"
APP_LICENSE_URL = "https://opensource.org/licenses/MIT"
APP_HOMEPAGE = "https://example.invalid/admin-acc"
APP_SUPPORT = "support@example.invalid"

APP_ID = "com.adminacc.console"
APP_USER_DATA_DIR = "Admin-Acc"
APP_CONFIG_FILE = "admin-acc.json"
APP_CREDENTIAL_FILE = "credentials.dat"

WINDOWS_COMPANY_NAME = APP_COMPANY
WINDOWS_PRODUCT_NAME = APP_NAME
WINDOWS_FILE_DESCRIPTION = APP_DESCRIPTION
WINDOWS_LEGAL_COPYRIGHT = APP_COPYRIGHT

VERSION_INFO = {
    "name": APP_NAME,
    "version": APP_VERSION,
    "description": APP_DESCRIPTION,
    "author": APP_AUTHOR,
    "company": APP_COMPANY,
    "copyright": APP_COPYRIGHT,
    "publisher": APP_PUBLISHER,
    "built_by": APP_BUILT_BY,
    "license": APP_LICENSE,
}


def version_string() -> str:
    """Return the human-readable version string used in titles and dialogs."""
    return f"{APP_NAME} v{APP_VERSION}"


def about_text() -> str:
    """Return the text shown in the About dialog."""
    return (
        f"{APP_NAME} {APP_VERSION}\n"
        f"{APP_DESCRIPTION}\n\n"
        f"{APP_COPYRIGHT}\n"
        f"Built by {APP_BUILT_BY}\n"
        f"License: {APP_LICENSE}"
    )
