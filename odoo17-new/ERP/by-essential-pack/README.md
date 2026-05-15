# Backyard Odoo Essential Pack #

The purpose of this repository is to maintain the selected high-quality Odoo addons.
We will use it as a base addons for Backyard ERP product along side with the customize per user.

_For example:_

### Princ SmartERP Project's Structure: ###
  - Odoo Community
  - by-essential-pack
  - princ-smarterp-customized

### Run the Unit-Tests ###

To run only tests on specified sub-repository

```
ODOO_PATH=path_to_your_odoo TEST_REPOS=sub_repository_to_test ./run-tests.sh

Ex.
ODOO_PATH=../odoo-community TEST_REPOS=oca-reporting-engine ./run-tests.sh
```

To run all tests on this repository

```
ODOO_PATH=path_to_your_odoo ./run-tests.sh

Ex.
ODOO_PATH=../odoo-community ./run-tests.sh
```