{
  lib,
  stdenvNoCC,
  makeWrapper,
  python3,
  gtk4,
  gtk4-layer-shell,
  grim,
  slurp,
  tesseract,
  translate-shell,
}:

let
  runtimePython = python3.withPackages (ps: [
    ps.pygobject3
    ps.pycairo
  ]);
in
stdenvNoCC.mkDerivation {
  pname = "game-translator-linux";
  version = "0.1.0";
  src = ./.;

  nativeBuildInputs = [ makeWrapper ];
  buildInputs = [
    gtk4
    gtk4-layer-shell
  ];

  doCheck = true;
  checkPhase = ''
    runHook preCheck
    ${runtimePython}/bin/python -m unittest discover -s tests -v
    runHook postCheck
  '';

  installPhase = ''
    runHook preInstall

    install -Dm755 src/game_translator_linux.py \
      "$out/share/game-translator-linux/game_translator_linux.py"

    makeWrapper ${runtimePython}/bin/python "$out/bin/game-translator-linux" \
      --add-flags "$out/share/game-translator-linux/game_translator_linux.py" \
      --prefix PATH : ${lib.makeBinPath [grim slurp tesseract translate-shell]} \
      --prefix GI_TYPELIB_PATH : ${lib.makeSearchPath "lib/girepository-1.0" [ gtk4 gtk4-layer-shell ]} \
      --prefix LD_LIBRARY_PATH : ${lib.makeLibraryPath [gtk4 gtk4-layer-shell]}

    runHook postInstall
  '';

  meta = {
    description = "Real-time OCR game subtitle translation overlay for Wayland";
    homepage = "https://github.com/kUmutUK/nixos-hyprland-vfio";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "game-translator-linux";
  };
}
