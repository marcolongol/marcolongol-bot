{
  description = "marcolongol-bot: Nx monorepo (Python, Errbot) development shell";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs?ref=nixos-unstable";

    flake-parts = {
      url = "github:hercules-ci/flake-parts";
      inputs.nixpkgs-lib.follows = "nixpkgs";
    };

    omninix = {
      url = "github:marcolongol/omninix/release-26.11";
      inputs = {
        nixpkgs.follows = "nixpkgs";
        flake-parts.follows = "flake-parts";
        systems.follows = "systems";
      };
    };

    # Not on PyPI. Pinned to a commit because it's a small project.
    errbot-webex = {
      url = "github:marksull/err-backend-cisco-webex-teams/675c480dae283473dc795a85db1522174bfe0c66";
      flake = false;
    };

    systems.url = "github:nix-systems/default/future-26.11";
  };

  outputs = {
    flake-parts,
    omninix,
    systems,
    ...
  } @ inputs:
    flake-parts.lib.mkFlake {inherit inputs;} {
      systems = import systems;

      imports = [
        omninix.flakeModules.default
        ./modules/flake
      ];
    };
}
