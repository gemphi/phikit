// Phiogy's start on iOS. Everything is in Rust: phiogy_main
// (src/phone.rs) keeps the person's files in the app's folder and runs
// Phiogy, which hands the main thread to UIKit and never returns.
extern void phiogy_main(void);

int main(int argc, char *argv[]) {
    (void)argc;
    (void)argv;
    phiogy_main();
    return 0;
}
