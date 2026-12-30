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
