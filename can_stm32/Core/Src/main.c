#include "main.h"

FDCAN_HandleTypeDef hfdcan1;
UART_HandleTypeDef  huart1;
DMA_HandleTypeDef   hdma_usart1_rx;
DMA_HandleTypeDef   hdma_usart1_tx;

void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_FDCAN1_Init(void);
static void MX_USART1_UART_Init(void);
static void MX_DMA_Init(void);

#define SOF_PATTERN  0xA5
#define CMD_CAN_406  0x21
#define CMD_CAN_55C  0x20
#define CMD_CAN_679  0x50
#define CMD_CAN_456  0x22

typedef struct {
    uint8_t cmd;
    uint8_t payload[4];
} FrameCom;

uint8_t  Rxdata[4];
FrameCom RxFrame;

FDCAN_RxHeaderTypeDef RxHeader;
uint8_t               RxData[8];

uint8_t SendFrameUart(FrameCom *frame);
void    SendFrameUart2(uint8_t cmd, uint8_t *payload);
void    NewFrameReceivedCallback(FrameCom *rxFrame);

int main(void)
{
    HAL_Init();
    SystemClock_Config();
    MX_GPIO_Init();
    MX_FDCAN1_Init();
    MX_DMA_Init();
    MX_USART1_UART_Init();

    BSP_LED_Init(LED_GREEN);
    BSP_PB_Init(BUTTON_USER, BUTTON_MODE_EXTI);

    FDCAN_FilterTypeDef filterConfig;
    filterConfig.IdType       = FDCAN_STANDARD_ID;
    filterConfig.FilterIndex  = 0;
    filterConfig.FilterType   = FDCAN_FILTER_MASK;
    filterConfig.FilterConfig = FDCAN_FILTER_TO_RXFIFO0;
    filterConfig.FilterID1    = 0x000;
    filterConfig.FilterID2    = 0x000;
    if (HAL_FDCAN_ConfigFilter(&hfdcan1, &filterConfig) != HAL_OK)
        Error_Handler();

    HAL_FDCAN_ConfigGlobalFilter(&hfdcan1,
        FDCAN_ACCEPT_IN_RX_FIFO0,
        FDCAN_REJECT,
        FDCAN_REJECT_REMOTE,
        FDCAN_REJECT_REMOTE);

    if (HAL_FDCAN_ActivateNotification(&hfdcan1,
            FDCAN_IT_RX_FIFO0_NEW_MESSAGE, 0) != HAL_OK)
        Error_Handler();

    if (HAL_FDCAN_Start(&hfdcan1) != HAL_OK)
        Error_Handler();

    HAL_UART_Receive_IT(&huart1, Rxdata, 1);

    /* ── Header CAN Débit Air (0x390) ── */
    FDCAN_TxHeaderTypeDef TxHeader;
    TxHeader.Identifier          = 0x390;
    TxHeader.IdType              = FDCAN_STANDARD_ID;
    TxHeader.TxFrameType         = FDCAN_DATA_FRAME;
    TxHeader.DataLength          = FDCAN_DLC_BYTES_8;
    TxHeader.ErrorStateIndicator = FDCAN_ESI_ACTIVE;
    TxHeader.BitRateSwitch       = FDCAN_BRS_OFF;
    TxHeader.FDFormat            = FDCAN_CLASSIC_CAN;
    TxHeader.TxEventFifoControl  = FDCAN_NO_TX_EVENTS;
    TxHeader.MessageMarker       = 0;

    uint8_t TxData[8] = {0};
    uint8_t counter   = 0;

    while (1)
    {
        /* ── Débit Air → CAN 0x390 + UART CMD 0x23 ── */
        TxData[0] = counter;
        TxData[4] = counter;
        if (HAL_FDCAN_AddMessageToTxFifoQ(&hfdcan1, &TxHeader, TxData) != HAL_OK)
            HAL_Delay(10);

        uint8_t payload_debit[4] = {0x00, 0x00, 0x00, counter};
        SendFrameUart2(0x23, payload_debit);

        counter++;
        HAL_Delay(500);
    }
}

void HAL_FDCAN_RxFifo0Callback(FDCAN_HandleTypeDef *hfdcan, uint32_t RxFifo0ITs)
{
    if (RxFifo0ITs & FDCAN_IT_RX_FIFO0_NEW_MESSAGE)
    {
        if (HAL_FDCAN_GetRxMessage(hfdcan, FDCAN_RX_FIFO0, &RxHeader, RxData) == HAL_OK)
        {
            uint8_t payload[4] = {0x00, 0x00, 0x00, 0x00};

            switch (RxHeader.Identifier)
            {
                case 0x406:
                    payload[3] = RxData[0];
                    SendFrameUart2(CMD_CAN_406, payload);
                    break;
                case 0x55C:
                    payload[0] = RxData[0];
                    payload[1] = RxData[1];
                    payload[2] = RxData[2];
                    payload[3] = RxData[3];
                    SendFrameUart2(CMD_CAN_55C, payload);
                    break;
                case 0x679:
                    payload[0] = 0x01;
                    SendFrameUart2(CMD_CAN_679, payload);
                    break;
                case 0x456:
                    payload[3] = RxData[3];
                    SendFrameUart2(CMD_CAN_456, payload);
                    break;
                case 0x390:
                    payload[3] = RxData[4];
                    SendFrameUart2(0x23, payload);
                    break;

                /* ── Nour — Tension Batterie (frame périodique) → CMD 0x24 ── */
                case 0x221:
                    payload[3] = RxData[0];
                    SendFrameUart2(0x24, payload);
                    break;

                /* ── Nour — Bouton Externe feedback → CMD 0x34 ── */
                case 0x222:
                    payload[0] = RxData[0];
                    payload[1] = RxData[1];
                    payload[2] = RxData[2];
                    payload[3] = RxData[3];
                    SendFrameUart2(0x34, payload);
                    break;

                case 0x401:
                    payload[0] = RxData[0];
                    payload[1] = RxData[1];
                    payload[2] = RxData[2];
                    payload[3] = RxData[3];
                    SendFrameUart2(0x31, payload);
                    break;
                case 0x402:
                    payload[0] = RxData[0];
                    payload[1] = RxData[1];
                    payload[2] = RxData[2];
                    payload[3] = RxData[3];
                    SendFrameUart2(0x32, payload);
                    break;
                case 0x790:
                    payload[0] = RxData[0];
                    payload[1] = RxData[1];
                    payload[2] = RxData[2];
                    payload[3] = RxData[3];
                    SendFrameUart2(0x33, payload);
                    break;
                default:
                    return;
            }
        }
    }
}

uint8_t SendFrameUart(FrameCom *frame)
{
    uint8_t buffer[6];
    buffer[0] = SOF_PATTERN;
    buffer[1] = frame->cmd;
    buffer[2] = frame->payload[0];
    buffer[3] = frame->payload[1];
    buffer[4] = frame->payload[2];
    buffer[5] = frame->payload[3];
    return (HAL_UART_Transmit_IT(&huart1, buffer, 6) != HAL_OK) ? 1 : 0;
}

void SendFrameUart2(uint8_t cmd, uint8_t *payload)
{
    uint8_t frame[6];
    frame[0] = SOF_PATTERN;
    frame[1] = cmd;
    frame[2] = payload[0];
    frame[3] = payload[1];
    frame[4] = payload[2];
    frame[5] = payload[3];
    HAL_UART_Transmit(&huart1, frame, 6, HAL_MAX_DELAY);
}

typedef enum {
    WAIT_FOR_SOF, WAIT_FOR_CMD,
    WAIT_FOR_DATA1, WAIT_FOR_DATA2,
    WAIT_FOR_DATA3, WAIT_FOR_DATA4
} FrameTypeDef;

static FrameTypeDef state = WAIT_FOR_SOF;

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    switch (state)
    {
        case WAIT_FOR_SOF:
            if (Rxdata[0] == SOF_PATTERN) state = WAIT_FOR_CMD;
            break;
        case WAIT_FOR_CMD:
            RxFrame.cmd = Rxdata[0];
            state = WAIT_FOR_DATA1;
            break;
        case WAIT_FOR_DATA1:
            RxFrame.payload[0] = Rxdata[0];
            state = WAIT_FOR_DATA2;
            break;
        case WAIT_FOR_DATA2:
            RxFrame.payload[1] = Rxdata[0];
            state = WAIT_FOR_DATA3;
            break;
        case WAIT_FOR_DATA3:
            RxFrame.payload[2] = Rxdata[0];
            state = WAIT_FOR_DATA4;
            break;
        case WAIT_FOR_DATA4:
            RxFrame.payload[3] = Rxdata[0];
            NewFrameReceivedCallback(&RxFrame);
            state = WAIT_FOR_SOF;
            break;
    }
    HAL_UART_Receive_IT(&huart1, Rxdata, 1);
}

void NewFrameReceivedCallback(FrameCom *rxFrame)
{
    uint8_t ack[4] = {0, 0, 0, 0};
    switch (rxFrame->cmd)
    {
        case 0x01:
            BSP_LED_On(LED_GREEN);
            SendFrameUart2(0x50, ack);
            break;
        case 0x02:
            BSP_LED_Off(LED_GREEN);
            SendFrameUart2(0x50, ack);
            break;

        /* ── Porte Droite ── */
        case 0x33:
        {
            FDCAN_TxHeaderTypeDef porteHeader;
            porteHeader.Identifier          = 0x790;
            porteHeader.IdType              = FDCAN_STANDARD_ID;
            porteHeader.TxFrameType         = FDCAN_DATA_FRAME;
            porteHeader.DataLength          = FDCAN_DLC_BYTES_8;
            porteHeader.ErrorStateIndicator = FDCAN_ESI_ACTIVE;
            porteHeader.BitRateSwitch       = FDCAN_BRS_OFF;
            porteHeader.FDFormat            = FDCAN_CLASSIC_CAN;
            porteHeader.TxEventFifoControl  = FDCAN_NO_TX_EVENTS;
            porteHeader.MessageMarker       = 0;
            uint8_t porteData[8] = {rxFrame->payload[0], 0, 0, 0, 0, 0, 0, 0};
            HAL_FDCAN_AddMessageToTxFifoQ(&hfdcan1, &porteHeader, porteData);
            break;
        }

        default:
            break;
    }
}

void SystemClock_Config(void)
{
    RCC_OscInitTypeDef RCC_OscInitStruct = {0};
    RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};
    HAL_PWREx_ControlVoltageScaling(PWR_REGULATOR_VOLTAGE_SCALE1);
    RCC_OscInitStruct.OscillatorType      = RCC_OSCILLATORTYPE_HSI;
    RCC_OscInitStruct.HSIState            = RCC_HSI_ON;
    RCC_OscInitStruct.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
    RCC_OscInitStruct.PLL.PLLState        = RCC_PLL_ON;
    RCC_OscInitStruct.PLL.PLLSource       = RCC_PLLSOURCE_HSI;
    RCC_OscInitStruct.PLL.PLLM           = RCC_PLLM_DIV1;
    RCC_OscInitStruct.PLL.PLLN           = 10;
    RCC_OscInitStruct.PLL.PLLP           = RCC_PLLP_DIV2;
    RCC_OscInitStruct.PLL.PLLQ           = RCC_PLLQ_DIV2;
    RCC_OscInitStruct.PLL.PLLR           = RCC_PLLR_DIV2;
    if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK) Error_Handler();
    RCC_ClkInitStruct.ClockType      = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK
                                     | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    RCC_ClkInitStruct.SYSCLKSource   = RCC_SYSCLKSOURCE_PLLCLK;
    RCC_ClkInitStruct.AHBCLKDivider  = RCC_SYSCLK_DIV1;
    RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV2;
    RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV2;
    if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_2) != HAL_OK) Error_Handler();
}

static void MX_FDCAN1_Init(void)
{
    hfdcan1.Instance                  = FDCAN1;
    hfdcan1.Init.ClockDivider         = FDCAN_CLOCK_DIV1;
    hfdcan1.Init.FrameFormat          = FDCAN_FRAME_CLASSIC;
    hfdcan1.Init.Mode                 = FDCAN_MODE_NORMAL;
    hfdcan1.Init.AutoRetransmission   = DISABLE;
    hfdcan1.Init.TransmitPause        = DISABLE;
    hfdcan1.Init.ProtocolException    = DISABLE;
    hfdcan1.Init.NominalPrescaler     = 10;
    hfdcan1.Init.NominalSyncJumpWidth = 1;
    hfdcan1.Init.NominalTimeSeg1      = 13;
    hfdcan1.Init.NominalTimeSeg2      = 2;
    hfdcan1.Init.DataPrescaler        = 10;
    hfdcan1.Init.DataSyncJumpWidth    = 1;
    hfdcan1.Init.DataTimeSeg1         = 13;
    hfdcan1.Init.DataTimeSeg2         = 2;
    hfdcan1.Init.StdFiltersNbr        = 0;
    hfdcan1.Init.ExtFiltersNbr        = 0;
    hfdcan1.Init.TxFifoQueueMode      = FDCAN_TX_FIFO_OPERATION;
    if (HAL_FDCAN_Init(&hfdcan1) != HAL_OK) Error_Handler();
}

static void MX_USART1_UART_Init(void)
{
    huart1.Instance                    = USART1;
    huart1.Init.BaudRate               = 115200;
    huart1.Init.WordLength             = UART_WORDLENGTH_8B;
    huart1.Init.StopBits               = UART_STOPBITS_1;
    huart1.Init.Parity                 = UART_PARITY_NONE;
    huart1.Init.Mode                   = UART_MODE_TX_RX;
    huart1.Init.HwFlowCtl              = UART_HWCONTROL_NONE;
    huart1.Init.OverSampling           = UART_OVERSAMPLING_16;
    huart1.Init.OneBitSampling         = UART_ONE_BIT_SAMPLE_DISABLE;
    huart1.Init.ClockPrescaler         = UART_PRESCALER_DIV1;
    huart1.AdvancedInit.AdvFeatureInit = UART_ADVFEATURE_NO_INIT;
    if (HAL_UART_Init(&huart1) != HAL_OK) Error_Handler();
    if (HAL_UARTEx_SetTxFifoThreshold(&huart1, UART_TXFIFO_THRESHOLD_1_8) != HAL_OK) Error_Handler();
    if (HAL_UARTEx_SetRxFifoThreshold(&huart1, UART_RXFIFO_THRESHOLD_1_8) != HAL_OK) Error_Handler();
    if (HAL_UARTEx_DisableFifoMode(&huart1) != HAL_OK) Error_Handler();
}

static void MX_DMA_Init(void)
{
    __HAL_RCC_DMAMUX1_CLK_ENABLE();
    __HAL_RCC_DMA1_CLK_ENABLE();
    HAL_NVIC_SetPriority(DMA1_Channel1_IRQn, 0, 0);
    HAL_NVIC_EnableIRQ(DMA1_Channel1_IRQn);
    HAL_NVIC_SetPriority(DMA1_Channel2_IRQn, 0, 0);
    HAL_NVIC_EnableIRQ(DMA1_Channel2_IRQn);
}

static void MX_GPIO_Init(void)
{
    __HAL_RCC_GPIOC_CLK_ENABLE();
    __HAL_RCC_GPIOF_CLK_ENABLE();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();
}

void Error_Handler(void)
{
    while (1) {}
}

#ifdef USE_FULL_ASSERT
void assert_failed(uint8_t *file, uint32_t line) {}
#endif
