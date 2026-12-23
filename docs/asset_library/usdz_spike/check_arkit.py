import sys
from pxr import UsdUtils
for path in sys.argv[1:]:
    c = UsdUtils.ComplianceChecker(arkit=True, skipARKitRootLayerCheck=False, rootPackageOnly=False)
    c.CheckCompliance(path)
    print("==", path)
    print("  errors:", len(c.GetErrors()))
    for e in c.GetErrors()[:8]:
        print("   E", e[:220])
    print("  failed rules:", len(c.GetFailedChecks()))
    for e in c.GetFailedChecks()[:8]:
        print("   F", e[:220])
    print("  warnings:", len(c.GetWarnings()))
    for e in c.GetWarnings()[:4]:
        print("   W", e[:220])
