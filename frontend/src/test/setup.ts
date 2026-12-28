import { configure } from '@testing-library/react';

// Central async timeout for findBy*/waitFor, raised so load does not cause spurious failures.
configure({ asyncUtilTimeout: 10_000 });
