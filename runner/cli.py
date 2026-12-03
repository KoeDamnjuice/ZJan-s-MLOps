"""Generic CLI; project-specific execution belongs to the project repository."""
import sys
from dispatch import main
if __name__ == '__main__':
    try: raise SystemExit(main())
    except (ValueError, OSError, KeyError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(2)
