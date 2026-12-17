import { copyFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { hapTasks } from '@ohos/hvigor-ohos-plugin';

// Hvigor may clean build/ after configuration and before collecting resources.
const rawfile = join(__dirname, '.generated/notices/rawfile');
mkdirSync(rawfile, { recursive: true });
for (const name of ['LICENSE', 'NOTICE']) {
  copyFileSync(join(__dirname, '../..', name), join(rawfile, name));
}

export default {
  system: hapTasks,
  plugins: []
};
