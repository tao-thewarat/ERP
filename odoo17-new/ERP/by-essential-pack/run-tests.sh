# Check if the ODOO_PATH has set
if [ -z "$ODOO_PATH" ]; then
  echo "ODOO_PATH is not set. Please set the ODOO_PATH environment variable."
  exit 1
fi

ADDONS_PATH=$(ls -d */ | sed 's:/*$::' | sed 's:^:./:' | tr '\n' ',' | sed 's/,$//')
ADDONS_PATH=${ODOO_PATH}/addons,$ADDONS_PATH

# Check if the TEST_REPOS has been set
if [ -z "$TEST_REPOS" ]; then
  echo "TEST_REPOS is not set. Using the current directory for tests."
  TEST_PATH="*/"
else
  echo "TEST_REPOS is set. Using $TEST_REPOS for tests."
  TEST_PATH="$TEST_REPOS/"
fi

for d in $TEST_PATH ; do
  echo "Running tests for $d"
  for module in $d*/ ; do
    echo "\tRunning tests in module: $module"

    DB_NAME=by-essential-pack-test-db-$(date +%s)
    echo "\t\tTest Database: $DB_NAME"

    MODULE_NAME=$(echo $module | sed 's:/*$::' | sed 's:^.*/::')
    RUN_CMD="$ODOO_PATH/odoo-bin --test-enable --xmlrpc-port=8070 --addons-path="$ADDONS_PATH" -i $MODULE_NAME -d $DB_NAME --stop-after-init"
    echo "\t\t$RUN_CMD"
    $RUN_CMD

    # Drop the test database
    echo "\t\tDrop the test database..."
    dropdb --if-exists $DB_NAME
    
  done
done