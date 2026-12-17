@Entry
@ComponentV2
struct Index {
  @Local private count: number = 0;

  build() {
    Scroll() {
      Column() {
        Image($r('app.media.app_icon'))
          .width(80)
          .height(80)
          .borderRadius(24)
          .accessibilityLevel('no')

        Text($r('app.string.title'))
          .fontSize(36)
          .fontWeight(FontWeight.Bold)
          .fontColor($r('app.color.ink'))
          .margin({ top: 20 })

        Text($r('app.string.greeting'))
          .fontSize(22)
          .fontWeight(FontWeight.Medium)
          .fontColor($r('app.color.primary'))
          .margin({ top: 6 })

        Text($r('app.string.description'))
          .fontSize(15)
          .fontColor($r('app.color.secondary'))
          .margin({ top: 8 })

        Column() {
          Text(`${this.count}`)
            .id('count')
            .fontSize(64)
            .fontWeight(FontWeight.Bold)
            .fontColor($r('app.color.ink'))
            .maxLines(1)
            .minFontSize(22)
            .maxFontSize(64)

          Text($r('app.string.count_label'))
            .fontSize(15)
            .fontColor($r('app.color.secondary'))

          Button($r('app.string.increment'))
            .id('increment')
            .width('100%')
            .height(52)
            .fontSize(18)
            .fontColor(Color.White)
            .backgroundColor($r('app.color.primary'))
            .margin({ top: 24 })
            .onClick(() => {
              this.count += 1;
            })

          Button($r('app.string.reset'))
            .id('reset')
            .height(48)
            .fontSize(16)
            .fontColor($r('app.color.primary'))
            .backgroundColor(Color.Transparent)
            .margin({ top: 4 })
            .onClick(() => {
              this.count = 0;
            })
        }
        .width('100%')
        .padding({ top: 20, bottom: 8, left: 24, right: 24 })
        .backgroundColor(Color.White)
        .borderRadius(28)
        .margin({ top: 32 })

        Text($r('app.string.version'))
          .fontSize(13)
          .fontColor($r('app.color.secondary'))
          .margin({ top: 24 })
      }
      .width('100%')
      .constraintSize({ maxWidth: 440 })
      .padding({ left: 24, right: 24, top: 40, bottom: 40 })
    }
    .width('100%')
    .height('100%')
    .align(Alignment.Center)
    .backgroundColor($r('app.color.background'))
  }
}
