{inputs, ...}: {
  perSystem = {
    pkgs,
    lib,
    ...
  }: {
    formatter = pkgs.alejandra;

    devShells.default = pkgs.mkShell {
      name = "marcolongol-bot";

      packages = [
        # The same version as CI. Renovate updates .nvmrc.
        pkgs."nodejs_${lib.fileContents ../../.nvmrc}"
        # Matches `packageManager` in package.json.
        pkgs.pnpm_12
        # Errbot doesn't declare support for anything newer.
        pkgs.python313
        pkgs.uv
        pkgs.git
        # Local k8s dev loop (Helm chart + Tilt).
        pkgs.tilt
        pkgs.kubectl
        pkgs.kubernetes-helm
      ];

      # uv's downloaded Pythons don't run on NixOS; use the flake's.
      UV_PYTHON = "${pkgs.python313}/bin/python3.13";
      UV_PYTHON_DOWNLOADS = "never";

      # Errbot loads the Webex backend from this folder.
      WEBEX_BACKEND_DIR = "${inputs.errbot-webex}";

      # NumPy's wheel expects the system's C++ library, which NixOS doesn't have.
      LD_LIBRARY_PATH = lib.optionalString pkgs.stdenv.hostPlatform.isLinux (lib.makeLibraryPath [pkgs.stdenv.cc.cc.lib]);
    };
  };
}
