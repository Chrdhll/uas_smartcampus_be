package main

import (
	"context"
	"fmt"
	"log"
	"os"
	"time"

	"github.com/gofiber/fiber/v2"
	"github.com/gofiber/fiber/v2/middleware/cors"
	"go.mongodb.org/mongo-driver/bson"
	"go.mongodb.org/mongo-driver/bson/primitive"
	"go.mongodb.org/mongo-driver/mongo"
	"go.mongodb.org/mongo-driver/mongo/options"
)

// Model Data Fasilitas
type Facility struct {
	ID          primitive.ObjectID `json:"id,omitempty" bson:"_id,omitempty"`
	Name        string             `json:"name" bson:"name"`
	Type        string             `json:"type" bson:"type"`
	Capacity    int                `json:"capacity" bson:"capacity"`
	IsAvailable bool               `json:"is_available" bson:"is_available"`
	BookedBy    string             `json:"bookedBy" bson:"bookedBy"`
}

var collection *mongo.Collection

func connectDB() {
	mongoURI := os.Getenv("MONGO_URI")
	if mongoURI == "" {
		mongoURI = "mongodb://root:password@mongo_db:27017"
	}

	var client *mongo.Client
	var err error

	for {
		clientOptions := options.Client().ApplyURI(mongoURI)
		client, err = mongo.Connect(context.TODO(), clientOptions)
		if err == nil {
			err = client.Ping(context.TODO(), nil)
			if err == nil {
				fmt.Println("✅ Connected to MongoDB!")
				break
			}
		}
		fmt.Println("⏳ Waiting for MongoDB... Retrying in 3 seconds")
		time.Sleep(3 * time.Second)
	}

	collection = client.Database("facility_db").Collection("facilities")
}

func main() {
	connectDB()
	app := fiber.New()
	app.Use(cors.New())

	// 1. GET ALL
	app.Get("/facilities", func(c *fiber.Ctx) error {
		var facilities []Facility
		opts := options.Find().SetSort(bson.D{
            {"is_available", -1}, 
            {"name", 1},
        })
		cursor, err := collection.Find(context.TODO(), bson.M{},opts)
		if err != nil {
			return c.Status(500).SendString(err.Error())
		}
		if err = cursor.All(context.TODO(), &facilities); err != nil {
			return c.Status(500).SendString(err.Error())
		}
		return c.JSON(facilities)
	})

	// 2. CREATE
	app.Post("/facilities", func(c *fiber.Ctx) error {
		facility := new(Facility)
		if err := c.BodyParser(facility); err != nil {
			return c.Status(400).SendString(err.Error())
		}
		facility.IsAvailable = true
		result, err := collection.InsertOne(context.TODO(), facility)
		if err != nil {
			return c.Status(500).SendString(err.Error())
		}
		return c.JSON(fiber.Map{"message": "Fasilitas ditambahkan", "id": result.InsertedID})
	})

	// 3. BOOKING (Update Status jadi False)
	app.Put("/facilities/:id/book", func(c *fiber.Ctx) error {
        id := c.Params("id")
        objID, _ := primitive.ObjectIDFromHex(id)

        // Baca User ID dari Body Request (Dikirim dari Flutter)
        type Request struct {
            UserID string `json:"user_id"`
        }
        var body Request
        if err := c.BodyParser(&body); err != nil {
            return c.Status(400).SendString("Invalid Request Body")
        }

        if body.UserID == "" {
            return c.Status(400).SendString("User ID is required")
        }

        // Update MongoDB: Set Unavailable & Isi BookedBy
        update := bson.M{
            "$set": bson.M{
                "is_available": false,
                "bookedBy":     body.UserID, // <--- INI KUNCINYA
            },
        }

        _, err := collection.UpdateOne(context.TODO(), bson.M{"_id": objID}, update)
        if err != nil {
            return c.Status(500).SendString(err.Error())
        }
        return c.JSON(fiber.Map{"message": "Booked successfully"})
    })

    // 4. RETURN (Kembalikan Ruangan) --> ROUTE BARU
    app.Put("/facilities/:id/return", func(c *fiber.Ctx) error {
        id := c.Params("id")
        objID, _ := primitive.ObjectIDFromHex(id)

        // Update MongoDB: Set Available & Kosongkan BookedBy
        update := bson.M{
            "$set": bson.M{
                "is_available": true,
                "bookedBy":     "",
            },
        }
        _, err := collection.UpdateOne(context.TODO(), bson.M{"_id": objID}, update)
        if err != nil {
            return c.Status(500).SendString(err.Error())
        }
        return c.JSON(fiber.Map{"message": "Returned successfully"})
    })

	// 5. UPDATE INFO (Edit Nama/Tipe/Kap)
	app.Put("/facilities/:id", func(c *fiber.Ctx) error {
		id := c.Params("id")
		objID, _ := primitive.ObjectIDFromHex(id)
		
		facility := new(Facility)
		if err := c.BodyParser(facility); err != nil {
			return c.Status(400).SendString(err.Error())
		}

		update := bson.M{
			"$set": bson.M{
				"name": facility.Name,
				"type": facility.Type,
				"capacity": facility.Capacity,
			},
		}
		
		_, err := collection.UpdateOne(context.TODO(), bson.M{"_id": objID}, update)
		if err != nil {
			return c.Status(500).SendString(err.Error())
		}
		return c.JSON(fiber.Map{"message": "Updated"})
	})

	// 6. DELETE
	app.Delete("/facilities/:id", func(c *fiber.Ctx) error {
		id := c.Params("id")
		objID, _ := primitive.ObjectIDFromHex(id)
		_, err := collection.DeleteOne(context.TODO(), bson.M{"_id": objID})
		if err != nil {
			return c.Status(500).SendString(err.Error())
		}
		return c.JSON(fiber.Map{"message": "Deleted"})
	})

	log.Fatal(app.Listen(":8080"))
}