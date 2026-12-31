#!/bin/sh
set -eu

mkdir -p "$GRIDVIEW_INSTANCE_PATH" "$GRIDVIEW_UPLOAD_FOLDER" "$GRIDVIEW_VERIFICATION_FOLDER"
chown gridview:gridview "$GRIDVIEW_INSTANCE_PATH" "$GRIDVIEW_UPLOAD_FOLDER" "$GRIDVIEW_VERIFICATION_FOLDER"
if [ -f "$GRIDVIEW_INSTANCE_PATH/gridview.db" ]; then
  chown gridview:gridview "$GRIDVIEW_INSTANCE_PATH/gridview.db"
fi

exec setpriv --reuid=10001 --regid=10001 --init-groups "$@"
