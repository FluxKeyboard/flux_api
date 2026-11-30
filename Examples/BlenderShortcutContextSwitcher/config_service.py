import os
import glob
import json
import platform


class ConfigService:
    WINDOWS_PACKAGE_NAME = "FluxGroup.FluxPolymath"

    def _windows_package_directory(self):
        local_app_data = os.environ.get("LOCALAPPDATA")

        if not local_app_data:
            user_profile = os.environ.get("USERPROFILE")
            if not user_profile:
                raise EnvironmentError(
                    "Neither LOCALAPPDATA nor USERPROFILE is set"
                )

            local_app_data = os.path.join(
                user_profile, "AppData", "Local"
            )

        # Sorted so the same folder is always chosen if more than one build is installed
        packages = sorted(glob.glob(os.path.join(
            glob.escape(local_app_data), "Packages", self.WINDOWS_PACKAGE_NAME + "_*"
        )))

        if not packages:
            raise FileNotFoundError(
                f"Polymath is not installed (no {self.WINDOWS_PACKAGE_NAME} package found)"
            )

        return packages[0]

    def get_flux_config_directory(self):
        system = platform.system().lower()

        if system == "windows":
            return os.path.join(self._windows_package_directory(), "LocalState", "flux", "config")

        elif system == "darwin":
            home = os.environ.get("HOME")

            if not home:
                raise EnvironmentError("HOME is not set")

            return os.path.join(
                home, "Library", "Application Support", "flux", "config"
            )

        elif system == "linux":
            # The XDG base directory spec ignores a relative XDG_DATA_HOME
            xdg_data_home = os.environ.get("XDG_DATA_HOME")
            home = os.environ.get("HOME")

            if xdg_data_home and os.path.isabs(xdg_data_home):
                base_directory = xdg_data_home
            elif home:
                base_directory = os.path.join(home, ".local", "share")
            else:
                raise EnvironmentError(
                    "Neither valid XDG_DATA_HOME nor HOME is set"
                )

            return os.path.join(base_directory, "flux", "config")

        else:
            raise OSError(
                f"Unsupported operating system: {platform.system()}"
            )

    def get_api_config(self):
        try:
            config_path = os.path.join(
                self.get_flux_config_directory(),
                "keys.json"
            )

            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)

            if config.get("apiActive") is not True:
                return None

            return {
                "apiActive": True,
                "openPort": config.get("openPort"),
                "publicKeyLocation": self._resolve_public_key_location(config.get("publicKeyLocation"))
            }

        except (FileNotFoundError, json.JSONDecodeError, PermissionError):
            return None

    def _resolve_public_key_location(self, location):
        # Current Polymath versions write the TLS certificate under %APPDATA%. When the MSIX install creates that
        # folder, Windows redirects it into the package's LocalCache\Roaming folder, but keys.json still records the
        # %APPDATA% path, which other apps cannot see. If the recorded folder is missing, we look in LocalCache
        if not location or os.path.isdir(location) or platform.system().lower() != "windows":
            return location

        app_data = os.environ.get("APPDATA")
        if not app_data:
            return location

        prefix = os.path.normcase(os.path.join(app_data, ""))
        if not os.path.normcase(location).startswith(prefix):
            return location

        redirected = os.path.join(
            self._windows_package_directory(), "LocalCache", "Roaming", location[len(prefix):]
        )

        return redirected if os.path.isdir(redirected) else location
