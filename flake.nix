{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = (import nixpkgs) {
          inherit system;
        };
        pythonEnv = pkgs.python3.withPackages (ps: with ps; [
          numpy
          scipy
          matplotlib
          pandas
        ]);
        src = pkgs.lib.sources.sourceByRegex ./. [
          "main\\.py"
          "insights"
          "insights/.*\\.py"
        ];
      in
      {
        packages.default = pkgs.writeShellApplication {
          name = "discord-insights";
          runtimeInputs = [ pythonEnv ];
          text = ''
            exec python3 ${src}/main.py "$@"
          '';
        };

        devShell = pkgs.mkShell {
          packages = [ pythonEnv ];
        };
      }
    );
}
